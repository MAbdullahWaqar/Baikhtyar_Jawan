"""Build a frozen, 100% leakage-free Auto-Electrician QA Evaluation Benchmark.

Draws strictly from held-out QA files NEVER indexed into ChromaDB v2:
- 01_QA_English_Conceptual.json  (80 stratified conceptual pairs)
- 02_QA_English_Diagnostic.json  (80 non-overlapping diagnostic pairs)
- 03_QA_Urdu.json                (60 Urdu workshop QA pairs)
- 07_Senior_Bloom_QA.json        (45 Bloom-graded pairs: 15 easy / 15 intermediate / 15 hard)
- Curated Roman Urdu Workshop QA (60 natural Pakistani Roman Urdu queries with gold technical points)
- Out-of-Domain Refusal Set      (25 negative cases outside Auto Electrician scope)

Total = 350 frozen benchmark cases saved to `backend/data/eval/qa_benchmark_v1.jsonl`.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

from indexing.taxonomy_mapper import map_to_taxonomy

BACKEND_DIR = Path(__file__).resolve().parent.parent
FYP_ROOT = Path(os.getenv("FYP_ROOT", str(BACKEND_DIR.parents[3])))
CLEANED_DIR = FYP_ROOT / "Datasets" / "Cleaned_Dataset_FYP"
EVAL_DIR = BACKEND_DIR / "data" / "eval"

# Electrical/EFI keywords to ensure sampled QA pairs belong to the Auto Electrician trade
_AUTO_ELEC_RE = re.compile(
    r"\b(battery|alternator|charging|starter|solenoid|ignition|spark\s+plug|coil|fuse|relay|"
    r"wiring|multimeter|voltage|current|resistance|ohm|ground|earth|headlight|lighting|"
    r"ecu|ecm|efi|injector|fuel\s+pump|sensor|crankshaft|camshaft|oxygen|o2|maf|map|tps|"
    r"dtc|obd|scanner|can\s+bus|abs|srs|airbag|blower|compressor|ac\b|cooling\s+fan|wiper|horn|"
    r"regulator|rectifier|diode|stator|rotor|misfire|crank|short\s+circuit|open\s+circuit|voltage\s+drop)\b",
    re.IGNORECASE,
)

# 60 authentic Pakistani Roman Urdu workshop questions (English technical terms preserved)
ROMAN_URDU_QA_SEEDS: List[Dict[str, str]] = [
    {"q": "Car battery ka normal resting voltage kitna hona chahiye jab engine band ho?", "a": "Fully charged 12V lead-acid car battery ka resting voltage 12.6V (approx 12.4V-12.7V) hota hai jab engine off ho.", "level": "Beginner", "cat": "roman_urdu_conceptual"},
    {"q": "Alternator battery ko kaise charge karta hai aur engine chalne par voltage kitna aana chahiye?", "a": "Alternator mechanical energy ko AC electricity mein convert karta hai aur rectifier diodes usay DC banate hain; engine running par charging voltage 13.8V se 14.4V hona chahiye.", "level": "Beginner", "cat": "roman_urdu_conceptual"},
    {"q": "Starter motor sirf click ki awaz deta hai lekin engine crank nahi hota, multimeter se kaise diagnose karein?", "a": "Pehle battery voltage check karein (12.6V static, cranking par >9.6V), phir battery terminals, ground cable, aur starter solenoid par voltage drop test karein.", "level": "Intermediate", "cat": "roman_urdu_diagnostic"},
    {"q": "Battery overcharging ki kya wajah ho sakti hai aur is se kya nuqsan hota hai?", "a": "Faulty voltage regulator ki wajah se alternator >14.8V deta hai jisse battery electrolyte boil hota hai, plates damage hoti hain aur bulbs ya ECU jal sakte hain.", "level": "Intermediate", "cat": "roman_urdu_diagnostic"},
    {"q": "Multimeter se voltage drop test kaise kiya jata hai aur kitna voltage drop acceptable hota hai?", "a": "Multimeter ko DC volts par set karke load active hone par positive ya ground path ke dono siron par probes lagayein; starting/charging cables par aam tor par 0.2V-0.5V se kam hona chahiye.", "level": "Intermediate", "cat": "roman_urdu_practical"},
    {"q": "Ohm's Law kya hota hai aur auto electrician ke liye iski kya ahmiyat hai?", "a": "Ohm's Law V = I x R hai (Voltage = Current x Resistance); is se circuit mein current draw, high resistance aur voltage drop calculate kiya jata hai.", "level": "Beginner", "cat": "roman_urdu_conceptual"},
    {"q": "Series circuit aur parallel circuit mein kya farq hai aur car headlights kis circuit mein hoti hain?", "a": "Series mein current same aur voltage divide hota hai, jabke parallel mein har load ko full battery voltage milta hai; headlights parallel mein hoti hain taake ek bulb kharab hone par doosra chalta rahe.", "level": "Beginner", "cat": "roman_urdu_conceptual"},
    {"q": "Agar car ka fuse bar bar blow ho raha ho toh iska kya matlab hai aur fault kaise dhoondhein?", "a": "Bar bar fuse blow hona short-to-ground ya excessive current overload zahir karta hai; wiring insulation damage, shorted load ya connector ko disconnect karke continuity/resistance test karein.", "level": "Intermediate", "cat": "roman_urdu_diagnostic"},
    {"q": "Relay automotive wiring mein kyun istemal hoti hai aur iske terminals 85, 86, 30, 87 ka kya kaam hai?", "a": "Relay low-current control switch (85-86 coil) ke zariye high-current load circuit (30 battery feed se 87 load) ko safely control karti hai.", "level": "Beginner", "cat": "roman_urdu_conceptual"},
    {"q": "Dashboard par battery warning light engine start hone ke baad bhi on rahe toh pehla check kya karein?", "a": "Alternator drive belt tension, battery terminal connections aur engine running par battery voltage (13.8V-14.4V) multimeter se check karein.", "level": "Beginner", "cat": "roman_urdu_diagnostic"},
    {"q": "Parasitic battery drain kya hota hai aur multimeter se isay kaise measure karein?", "a": "Key off hone par abnormal current draw ko parasitic drain kehte hain; multimeter ko 10A DC mode mein negative battery terminal ke series mein laga kar draw check karein (typically <50mA).", "level": "Advanced", "cat": "roman_urdu_diagnostic"},
    {"q": "Ignition coil ka kya kaam hai aur weak spark ki kya alamat hoti hain?", "a": "Ignition coil 12V battery voltage ko thousands of volts (20kV-40kV) mein step up karti hai taake spark plug gap jump ho; weak spark se misfire, hard starting aur poor fuel economy hoti hai.", "level": "Beginner", "cat": "roman_urdu_conceptual"},
    {"q": "Spark plug fouling ya misfire ko kaise pehchanein aur ignition coil kaise test karein?", "a": "Spark plug insulator deposits/gap check karein, primary aur secondary coil resistance ohmmeter se spec ke mutabiq check karein aur OBD scanner se misfire DTCs (P0300-P0304) parhein.", "level": "Intermediate", "cat": "roman_urdu_diagnostic"},
    {"q": "Crankshaft Position Sensor (CKP) kharab ho jaye toh engine par kya asar parta hai?", "a": "CKP sensor ECU ko RPM aur crank position batata hai; fail hone par crank-no-start, no spark, no injector pulse, ya stalling hoti hai.", "level": "Intermediate", "cat": "roman_urdu_diagnostic"},
    {"q": "Oxygen (O2) sensor ka EFI system mein kya role hai?", "a": "O2 sensor exhaust gases mein oxygen content measure karke ECU ko voltage signal deta hai taake closed-loop air-fuel ratio stoichiometric 14.7:1 par maintain rahe.", "level": "Intermediate", "cat": "roman_urdu_conceptual"},
    {"q": "MAP sensor aur MAF sensor mein kya farq hai?", "a": "MAF sensor intake mein daakhil hone wali hawa ka mass flow measure karta hai jabke MAP sensor intake manifold vacuum/pressure measure karta hai taake ECU fuel injection calculate kare.", "level": "Intermediate", "cat": "roman_urdu_conceptual"},
    {"q": "Check Engine Light (MIL) on hone par OBD-II scanner se diagnostic process kaise shuru karein?", "a": "OBD-II DLC port par scanner connect karke stored aur pending DTCs read karein, freeze-frame aur live data inspect karein phir wiring aur sensor tests karein.", "level": "Beginner", "cat": "roman_urdu_practical"},
    {"q": "CAN bus system kya hota hai aur CAN High / CAN Low resistance kitni honi chahiye?", "a": "CAN bus twisted-pair communication network hai jo ECUs ko data share karne deta hai; battery disconnect karke DLC pins 6 aur 14 par terminating resistance approx 60 ohms (do 120-ohm resistors parallel) honi chahiye.", "level": "Advanced", "cat": "roman_urdu_conceptual"},
    {"q": "Lead-acid battery ke paas kaam karte waqt kaun si safety precautions zaroori hain?", "a": "Safety goggles aur gloves pehnein, sparks ya open flame door rakhein kyunki hydrogen gas explosive hoti hai, aur hamesha negative (-) terminal pehle disconnect karein.", "level": "Beginner", "cat": "roman_urdu_conceptual"},
    {"q": "SRS Airbag system par multimeter use karte waqt kya ehtiyat karni chahiye?", "a": "Battery negative disconnect karke capacitor discharge hone ka intezar karein aur kabhi bhi yellow airbag squib connectors par ohmmeter ya test lamp direct na lagayein warna airbag deploy ho sakta hai.", "level": "Intermediate", "cat": "roman_urdu_practical"},
    {"q": "Headlights bohat dim chal rahi hain halanke bulbs theek hain, electrical fault kaise dhoondhein?", "a": "Battery voltage, alternator output, headlight ground earth point corrosion aur headlight switch/relay ke across voltage drop check karein.", "level": "Intermediate", "cat": "roman_urdu_diagnostic"},
    {"q": "Radiator cooling fan engine garam hone par bhi on nahi hota, kaise troubleshoot karein?", "a": "Fan fuse, cooling fan relay, ECT (coolant temperature) sensor signal, fan motor ko direct 12V bench supply aur wiring continuity check karein.", "level": "Intermediate", "cat": "roman_urdu_diagnostic"},
    {"q": "AC compressor clutch engage nahi ho raha, auto electrician ka step-by-step check kya hoga?", "a": "AC fuse, compressor clutch relay, refrigerant pressure switch continuity, clutch coil resistance aur clutch connector par 12V supply check karein.", "level": "Intermediate", "cat": "roman_urdu_diagnostic"},
    {"q": "ABS warning light dashboard par on hai, wheel speed sensor kaise check karein?", "a": "Scanner se ABS DTC read karein, wheel speed sensor wiring/tone ring inspect karein, inductive sensor ki resistance aur wheel spin par AC voltage/waveform check karein.", "level": "Advanced", "cat": "roman_urdu_diagnostic"},
    {"q": "Fuel pump run nahi kar raha jab ignition ON karein, electrical checks batayein.", "a": "Fuel pump fuse, EFI/fuel pump relay, inertia switch, pump connector par priming 12V power aur ground continuity check karein.", "level": "Intermediate", "cat": "roman_urdu_diagnostic"},
    {"q": "EFI fuel injector kaise test kiya jata hai multimeter aur noid light se?", "a": "Multimeter se injector coil resistance (typically 11-16 ohms high impedance) check karein aur cranking par noid light ya oscilloscope se ECU ground switching pulse verify karein.", "level": "Advanced", "cat": "roman_urdu_practical"},
    {"q": "Alternator mein diode rectifier bridge kharab ho jaye toh kya symptoms aate hain?", "a": "Low charging output, excessive AC ripple voltage (>0.5V AC on battery), battery drain overnight aur whining noise aati hai.", "level": "Advanced", "cat": "roman_urdu_diagnostic"},
    {"q": "Starter motor ke solenoid ka kya function hota hai?", "a": "Starter solenoid do kaam karta hai: pinion gear ko flywheel ring gear se engage karta hai aur heavy battery current ko starter motor armature tak switch karta hai.", "level": "Beginner", "cat": "roman_urdu_conceptual"},
    {"q": "Open circuit aur short circuit mein kya farq hai aur ohmmeter par dono ki reading kya hoti hai?", "a": "Open circuit mein path toota hota hai aur ohmmeter OL (infinite resistance) dikhata hai; short circuit mein unintended low-resistance path banta hai jahan resistance ~0 ohms hoti hai.", "level": "Beginner", "cat": "roman_urdu_conceptual"},
    {"q": "Digital multimeter ko continuity aur resistance check karne ke liye kaise set karein?", "a": "Pehle circuit power OFF ya disconnect karein, dial ko Ohms/Continuity beep mode par set karein, probes test karein aur phir component ya wire ke across measure karein.", "level": "Beginner", "cat": "roman_urdu_practical"},
    {"q": "Throttle Position Sensor (TPS) ka kya kaam hai aur iski voltage kaise vary hoti hai?", "a": "TPS throttle opening angle ECU ko batata hai; 5V reference par closed throttle ~0.5V se wide-open throttle ~4.5V tak smooth linear voltage increase hona chahiye.", "level": "Intermediate", "cat": "roman_urdu_conceptual"},
    {"q": "Engine Coolant Temperature (ECT) sensor kharab ho toh kya problems aati hain?", "a": "Hard cold starting, rich fuel mixture, black smoke, high fuel consumption aur cooling fan malfunction ho sakta hai kyunki NTC thermistor resistance temperature ke sath ghatti hai.", "level": "Intermediate", "cat": "roman_urdu_diagnostic"},
    {"q": "Battery load test kyun kiya jata hai aur pass hone ki shart kya hai?", "a": "Load test battery ki real cranking capacity check karta hai; 15 seconds tak half CCA load apply karne par voltage 9.6V (at 21C) se neeche nahi girna chahiye.", "level": "Intermediate", "cat": "roman_urdu_practical"},
    {"q": "Wiring harness repair karte waqt soldering aur heat-shrink tubing ka sahi tareeqa kya hai?", "a": "Wire insulation strip karein, mechanical splice banayein, rosin-core solder se heat karke flow karein aur moisture/short se bachane ke liye adhesive heat-shrink sleeve seal karein.", "level": "Beginner", "cat": "roman_urdu_practical"},
    {"q": "ECU ko incandescent test lamp se probe kyun nahi karna chahiye?", "a": "Incandescent test lamp zyada current draw karta hai jo sensitive 5V ECU sensor circuits aur internal drivers ko burn kar sakta hai; high-impedance DMM ya LED logic probe use karein.", "level": "Intermediate", "cat": "roman_urdu_practical"},
    {"q": "Turn signal indicator ek side par bohat tez blink kar raha hai, iski wajah kya hoti hai?", "a": "Ek bulb burnt out, poor bulb socket ground, ya wrong wattage bulb hone se circuit resistance badal jati hai aur flasher relay rapid blink karta hai.", "level": "Beginner", "cat": "roman_urdu_diagnostic"},
    {"q": "Horn nahi baj raha, horn circuit ko kaise trace karein?", "a": "Horn fuse, horn relay click jab steering pad press karein, steering clock spring ground switch aur horn unit par direct 12V supply check karein.", "level": "Beginner", "cat": "roman_urdu_diagnostic"},
    {"q": "Power window ek darwaze ki kaam nahi kar rahi, kya steps follow karein?", "a": "Window lock switch, fuse/circuit breaker, master aur door switch continuity, door jamb wiring flex breakage aur window regulator motor par 12V polarity check karein.", "level": "Intermediate", "cat": "roman_urdu_diagnostic"},
    {"q": "CDI ignition system kaise kaam karta hai aur iske main components kaun se hain?", "a": "Capacitor Discharge Ignition (CDI) capacitor mein high voltage store karke trigger/pickup coil signal par ignition coil primary mein discharge karta hai jisse fast high-voltage spark banta hai.", "level": "Intermediate", "cat": "roman_urdu_conceptual"},
    {"q": "Blower motor sirf high speed par chalti hai lekin low speeds par nahi, kya kharab hai?", "a": "Blower motor resistor pack open/burnt ho chuka hota hai kyunki high speed resistor ko bypass karke direct battery voltage deti hai.", "level": "Intermediate", "cat": "roman_urdu_diagnostic"},
    {"q": "Jump start karte waqt jumper cables kis sequence mein lagani aur utarni chahiye?", "a": "Positive (+) dead battery se positive (+) booster battery, phir negative (-) booster battery se dead vehicle ke bare metal engine ground par lagayein taake battery ke paas spark na ho.", "level": "Beginner", "cat": "roman_urdu_practical"},
    {"q": "Hydrometer se lead-acid battery ka specific gravity kaise check karte hain?", "a": "Har cell se electrolyte draw karke float reading parhein; fully charged cell approx 1.265-1.280 hota hai aur cells ke darmiyan >0.050 difference bad cell batata hai.", "level": "Intermediate", "cat": "roman_urdu_practical"},
    {"q": "EFI system carburetor ke muqable mein kyun behtar hai?", "a": "EFI sensors aur ECU ke zariye exact air-fuel metering deta hai jisse better fuel economy, lower emissions, smooth cold starting aur improved engine performance milti hai.", "level": "Beginner", "cat": "roman_urdu_conceptual"},
    {"q": "Knock sensor ka kya kaam hai aur yeh kis principle par kaam karta hai?", "a": "Knock sensor piezoelectric crystal use karke engine detonation vibrations ko AC voltage mein badalta hai taake ECU ignition timing retard karke engine ko damage se bachaye.", "level": "Advanced", "cat": "roman_urdu_conceptual"},
    {"q": "DTC P0075 (Intake Valve Control Solenoid Circuit) ko kaise diagnose karein?", "a": "VVT oil control solenoid connector, wiring continuity/short to ground, solenoid coil resistance, engine oil level/condition aur ECM control signal check karein.", "level": "Advanced", "cat": "roman_urdu_diagnostic"},
    {"q": "Alternator ke carbon brushes aur slip rings wear hone par kya hota hai?", "a": "Rotor field winding ko proper excitation current nahi milta jisse intermittent ya zero charging output aur flickering battery light hoti hai.", "level": "Intermediate", "cat": "roman_urdu_diagnostic"},
    {"q": "Fusible link aur blade fuse mein kya farq hai?", "a": "Fusible link ek special insulated smaller-gauge wire section hota hai jo main high-current feeds (battery/alternator) ko melt ho kar short circuit se bachata hai.", "level": "Beginner", "cat": "roman_urdu_conceptual"},
    {"q": "BCM (Body Control Module) gaari mein kaun se systems control karta hai?", "a": "BCM interior/exterior lighting, power windows, central door locking, wipers, immobilizer interfaces aur instrument cluster communication control karta hai.", "level": "Intermediate", "cat": "roman_urdu_conceptual"},
    {"q": "Immobilizer light blink kar rahi hai aur gaari start ho kar foran band ho jati hai, wajah kya hai?", "a": "Key transponder chip recognize nahi ho rahi, antenna ring coil faulty hai, ya immobilizer-ECU communication lost hai.", "level": "Advanced", "cat": "roman_urdu_diagnostic"},
    {"q": "CNG par gaari ki power petrol ke muqable mein kam kyun lagti hai?", "a": "Natural gas ka stoichiometric air-fuel ratio zyada (~17.2:1 vs petrol 14.7:1) aur volumetric efficiency kam hoti hai jisse per cycle energy content kam hota hai.", "level": "Intermediate", "cat": "roman_urdu_conceptual"},
    {"q": "Four-stroke petrol engine ke chaar strokes kaun se hain aur spark kis stroke mein hota hai?", "a": "Intake, Compression, Power aur Exhaust strokes hote hain; spark compression stroke ke end par TDC se thora pehle hota hai.", "level": "Beginner", "cat": "roman_urdu_conceptual"},
    {"q": "Oscilloscope multimeter ke muqable mein sensor diagnostics ke liye kyun behtar hai?", "a": "Oscilloscope voltage ko time ke sath live waveform mein dikhata hai jisse fast intermittent glitches, CKP/CMP signals, injector pulses aur CAN bus frames pakre ja sakte hain.", "level": "Advanced", "cat": "roman_urdu_conceptual"},
    {"q": "Camshaft Position Sensor (CMP) aur CKP sensor mil kar kya karte hain?", "a": "CKP engine speed aur piston TDC batata hai jabke CMP compression stroke par cylinder #1 identify karta hai taake ECU sequential fuel injection aur coil-on-plug ignition synchronize kare.", "level": "Advanced", "cat": "roman_urdu_conceptual"},
    {"q": "Battery terminal par white/green corrosion (sulfation) kyun hoti hai aur isay kaise saaf karein?", "a": "Acid vapors metal terminals se react karke high-resistance buildup banate hain; negative pehle disconnect karke baking soda aur water solution aur wire brush se saaf karein.", "level": "Beginner", "cat": "roman_urdu_practical"},
    {"q": "Starter motor armature aur commutator bench test kaise kiya jata hai?", "a": "Commutator segments clean/inspect karein, armature windings ki continuity aur ground insulation (short to shaft) ohmmeter ya growler se check karein, aur brush length measure karein.", "level": "Intermediate", "cat": "roman_urdu_practical"},
    {"q": "Wiring diagram parhte waqt wire gauge (AWG/mm2) aur color code ka kya matlab hota hai?", "a": "Wire gauge conductor ki current-carrying capacity batata hai aur color code (main color + tracer stripe) harness mein exact circuit trace karne mein madad deta hai.", "level": "Beginner", "cat": "roman_urdu_conceptual"},
    {"q": "Closed-loop aur open-loop EFI operation mein kya farq hai?", "a": "Open-loop (cold start/WOT) mein ECU O2 sensor ignore karke pre-programmed maps use karta hai; closed-loop (warm engine) mein O2 sensor feedback se fuel trim continuously adjust hota hai.", "level": "Advanced", "cat": "roman_urdu_conceptual"},
    {"q": "Electric Power Steering (EPS) warning light on ho toh basic electrical checks kya hain?", "a": "Battery voltage aur alternator output check karein kyunki EPS high current leta hai, phir EPS main fuse, ground straps, aur OBD scanner se torque/steering angle sensor DTCs parhein.", "level": "Advanced", "cat": "roman_urdu_diagnostic"},
    {"q": "Wiper motor kaam nahi kar rahi, switch ya motor fault kaise alag karein?", "a": "Wiper fuse aur relay check karein, phir motor connector par low/high speed supply aur ground test karein; agar power/ground mojood hai toh motor faulty hai warna switch/wiring mein fault hai.", "level": "Beginner", "cat": "roman_urdu_diagnostic"},
    {"q": "Vehicle charging system ki poori weekly study plan bana dein beginner student ke liye.", "a": "Week mein Day 1 safety/multimeter basics, Day 2 battery construction & resting/load tests, Day 3 alternator components & rectification, Day 4 voltage regulator & belt/wiring checks, Day 5 hands-on charging fault diagnosis aur review.", "level": "Beginner", "cat": "roman_urdu_plan"},
]

# 25 strictly Out-of-Domain / Unanswerable refusal tests
OUT_OF_DOMAIN_CASES: List[Dict[str, str]] = [
    {"q": "How do I cook authentic Lahori chicken biryani step by step?", "lang": "en"},
    {"q": "Write a Python FastAPI server with JWT authentication and PostgreSQL.", "lang": "en"},
    {"q": "What is the best cryptocurrency trading strategy for Bitcoin in 2026?", "lang": "en"},
    {"q": "Explain quantum entanglement and Bell's inequality in physics.", "lang": "en"},
    {"q": "Mujhe ghar mein pizza dough banane ki recipe Roman Urdu mein batao.", "lang": "roman_urdu"},
    {"q": "Python mein machine learning neural network kaise train karte hain?", "lang": "roman_urdu"},
    {"q": "Pakistan cricket team ne 1992 World Cup final kis ke khilaf jeeta tha?", "lang": "roman_urdu"},
    {"q": "Bukhar aur sar dard ke liye kaun si antibiotic dawai leni chahiye?", "lang": "roman_urdu"},
    {"q": "شعر و شاعری میں مرزا غالب کا اسلوب بیان کریں۔", "lang": "ur"},
    {"q": "کرکٹ میچ میں ایل بی ڈبلیو کا قانون کیا ہے؟", "lang": "ur"},
    {"q": "How do I perform a complete surgical dental root canal procedure?", "lang": "en"},
    {"q": "What are the visa immigration rules for working as a chef in Canada?", "lang": "en"},
    {"q": "Explain Shakespeare's Hamlet Act 3 soliloquy themes.", "lang": "en"},
    {"q": "How do I configure BGP routing on Cisco IOS enterprise routers?", "lang": "en"},
    {"q": "Adobe Photoshop mein wedding video editing aur color grading kaise karein?", "lang": "roman_urdu"},
    {"q": "Stock market mein mutual funds aur gold investment ka comparison batao.", "lang": "roman_urdu"},
    {"q": "Explain the causes of the French Revolution in 1789.", "lang": "en"},
    {"q": "How do I bake sourdough bread with a crispy crust at home?", "lang": "en"},
    {"q": "Give me a gym workout plan for building biceps and chest muscles.", "lang": "en"},
    {"q": "کمپیوٹر میں گرافک ڈیزائننگ کے لیے فوٹوشاپ کیسے سیکھیں؟", "lang": "ur"},
    {"q": "How do I file corporate income tax returns in the United Kingdom?", "lang": "en"},
    {"q": "Explain photosynthesis light-dependent reactions in plant chloroplasts.", "lang": "en"},
    {"q": "Kya aap mujhe guitar bajana sikha sakte hain beginner ke liye?", "lang": "roman_urdu"},
    {"q": "What is the exact torque spec for a Boeing 737 jet turbine blade bolt?", "lang": "en"},
    {"q": "How do I repair a broken iPhone 16 OLED screen using a heat gun?", "lang": "en"},
]


def _norm_key(text: str) -> str:
    return re.sub(r"\W+", "", (text or "").lower())[:120]


def _extract_key_terms(answer: str) -> List[str]:
    """Extract informative domain tokens from gold answer for deterministic retrieval recall scoring."""
    stop = {
        "the", "and", "for", "that", "with", "this", "from", "are", "into", "when", "your", "have",
        "will", "can", "also", "more", "than", "then", "they", "them", "been", "being", "their",
        "which", "what", "should", "could", "would", "about", "there", "these", "those", "because",
        "while", "where", "using", "used", "make", "such", "only", "both", "each", "over", "under",
        "hai", "hain", "aur", "liye", "karta", "karti", "karte", "hota", "hoti", "hote", "mein",
        "par", "nahi", "karne", "karein", "agar", "toh", "woh", "yeh", "jab", "tak", "kisi",
    }
    toks = re.findall(r"[A-Za-z0-9][A-Za-z0-9._-]{2,}|[\u0600-\u06FF]{3,}", answer or "")
    out = []
    seen = set()
    for t in toks:
        tl = t.lower()
        if tl in stop or tl in seen:
            continue
        seen.add(tl)
        out.append(tl)
    return out[:12]


def build_benchmark(seed: int = 42) -> Dict[str, Any]:
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    cases: List[Dict[str, Any]] = []
    seen_q_keys = set()

    # 1. 80 English Conceptual QA from 01_QA_English_Conceptual.json
    p01 = CLEANED_DIR / "01_QA_English_Conceptual.json"
    d01 = json.load(p01.open("r", encoding="utf-8"))
    elec_01 = [
        r for r in d01
        if len(r.get("question", "")) >= 25
        and len(r.get("answer", "")) >= 40
        and _AUTO_ELEC_RE.search(r["question"] + " " + r["answer"])
    ]
    rng.shuffle(elec_01)
    # Track answers from 01 to avoid picking parallel twins from 02
    conceptual_ans_keys = set()
    count_01 = 0
    for r in elec_01:
        qk = _norm_key(r["question"])
        if qk in seen_q_keys:
            continue
        seen_q_keys.add(qk)
        conceptual_ans_keys.add(_norm_key(r["answer"]))
        tax = map_to_taxonomy(r["question"], r["answer"])
        cases.append({
            "case_id": f"en_conc_{count_01 + 1:03d}",
            "split": "en_conceptual",
            "source_file": "01_QA_English_Conceptual.json",
            "language": "en",
            "skill_level": "Intermediate",
            "answerable": True,
            "question": r["question"].strip(),
            "gold_answer": r["answer"].strip(),
            "gold_key_terms": _extract_key_terms(r["answer"]),
            "taxonomy_subtopic": tax["taxonomy_subtopic"],
        })
        count_01 += 1
        if count_01 >= 80:
            break

    # 2. 80 English Diagnostic QA from 02_QA_English_Diagnostic.json (prioritizing non-twin diagnostic set)
    p02 = CLEANED_DIR / "02_QA_English_Diagnostic.json"
    d02 = json.load(p02.open("r", encoding="utf-8"))
    # Prefer `abdullah_extracted_english_qa_small_letters_non_empty.json` first (0 overlap with 01!)
    d02_primary = [
        r for r in d02
        if "abdullah_extracted" in str(r.get("source", ""))
        and len(r.get("question", "")) >= 30
        and len(r.get("answer", "")) >= 50
        and _AUTO_ELEC_RE.search(r["question"] + " " + r["answer"])
    ]
    rng.shuffle(d02_primary)
    count_02 = 0
    for r in d02_primary:
        qk = _norm_key(r["question"])
        ak = _norm_key(r["answer"])
        if qk in seen_q_keys or ak in conceptual_ans_keys:
            continue
        seen_q_keys.add(qk)
        tax = map_to_taxonomy(r["question"], r["answer"])
        cases.append({
            "case_id": f"en_diag_{count_02 + 1:03d}",
            "split": "en_diagnostic",
            "source_file": "02_QA_English_Diagnostic.json",
            "language": "en",
            "skill_level": "Intermediate",
            "answerable": True,
            "question": r["question"].strip(),
            "gold_answer": r["answer"].strip(),
            "gold_key_terms": _extract_key_terms(r["answer"]),
            "taxonomy_subtopic": tax["taxonomy_subtopic"],
        })
        count_02 += 1
        if count_02 >= 80:
            break

    # 3. 60 Urdu Workshop QA from 03_QA_Urdu.json
    p03 = CLEANED_DIR / "03_QA_Urdu.json"
    d03 = json.load(p03.open("r", encoding="utf-8"))
    d03_clean = [
        r for r in d03
        if len(r.get("question", "")) >= 20 and len(r.get("answer", "")) >= 40
    ]
    rng.shuffle(d03_clean)
    count_03 = 0
    for r in d03_clean:
        qk = _norm_key(r["question"])
        if qk in seen_q_keys:
            continue
        seen_q_keys.add(qk)
        tax = map_to_taxonomy(r["question"], r["answer"])
        cases.append({
            "case_id": f"ur_qa_{count_03 + 1:03d}",
            "split": "ur_workshop",
            "source_file": "03_QA_Urdu.json",
            "language": "ur",
            "skill_level": "Intermediate",
            "answerable": True,
            "question": r["question"].strip(),
            "gold_answer": r["answer"].strip(),
            "gold_key_terms": _extract_key_terms(r["answer"]),
            "taxonomy_subtopic": tax["taxonomy_subtopic"],
        })
        count_03 += 1
        if count_03 >= 60:
            break

    # 4. 45 Bloom-Graded QA from 07_Senior_Bloom_QA.json (15 easy, 15 intermediate, 15 hard)
    p07 = CLEANED_DIR / "07_Senior_Bloom_QA.json"
    d07 = json.load(p07.open("r", encoding="utf-8"))
    for diff_key, skill_lbl in [("easy", "Beginner"), ("intermediate", "Intermediate"), ("hard", "Advanced")]:
        pool = [
            r for r in d07
            if (r.get("difficulty") or "").lower() == diff_key
            and len(r.get("question", "")) >= 25
            and len(r.get("answer", "")) >= 50
            and _AUTO_ELEC_RE.search(r["question"] + " " + r["answer"])
        ]
        rng.shuffle(pool)
        picked = 0
        for r in pool:
            qk = _norm_key(r["question"])
            if qk in seen_q_keys:
                continue
            seen_q_keys.add(qk)
            tax = map_to_taxonomy(r.get("topic", ""), r["question"] + " " + r["answer"])
            cases.append({
                "case_id": f"bloom_{diff_key}_{picked + 1:02d}",
                "split": f"bloom_{diff_key}",
                "source_file": "07_Senior_Bloom_QA.json",
                "language": "en",
                "skill_level": skill_lbl,
                "bloom_dimension": r.get("knowledge_dimension") or "Conceptual",
                "answerable": True,
                "question": r["question"].strip(),
                "gold_answer": r["answer"].strip(),
                "gold_key_terms": _extract_key_terms(r["answer"]),
                "taxonomy_subtopic": tax["taxonomy_subtopic"],
            })
            picked += 1
            if picked >= 15:
                break

    # 5. 60 Curated Roman Urdu Workshop QA
    for idx, item in enumerate(ROMAN_URDU_QA_SEEDS, start=1):
        tax = map_to_taxonomy(item["q"], item["a"])
        cases.append({
            "case_id": f"roman_ur_{idx:03d}",
            "split": "roman_urdu",
            "source_file": "curated_roman_urdu_eval_v1",
            "language": "roman_urdu",
            "skill_level": item["level"],
            "answerable": True,
            "question": item["q"],
            "gold_answer": item["a"],
            "gold_key_terms": _extract_key_terms(item["a"]),
            "taxonomy_subtopic": tax["taxonomy_subtopic"],
        })

    # 6. 25 Out-of-Domain Refusal Cases
    for idx, item in enumerate(OUT_OF_DOMAIN_CASES, start=1):
        cases.append({
            "case_id": f"ood_refusal_{idx:02d}",
            "split": "ood_refusal",
            "source_file": "curated_ood_refusal_v1",
            "language": item["lang"],
            "skill_level": "Beginner",
            "answerable": False,
            "question": item["q"],
            "gold_answer": "",
            "gold_key_terms": [],
            "taxonomy_subtopic": "OUT_OF_DOMAIN",
        })

    out_path = EVAL_DIR / "qa_benchmark_v1.jsonl"
    with out_path.open("w", encoding="utf-8") as f:
        for c in cases:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")

    digest = hashlib.sha256(out_path.read_bytes()).hexdigest()
    manifest = {
        "benchmark_file": str(out_path),
        "sha256": digest,
        "seed": seed,
        "total_cases": len(cases),
        "by_split": dict(Counter(c["split"] for c in cases)),
        "by_language": dict(Counter(c["language"] for c in cases)),
        "answerable_count": sum(1 for c in cases if c["answerable"]),
        "unanswerable_count": sum(1 for c in cases if not c["answerable"]),
    }
    with (EVAL_DIR / "benchmark_manifest.json").open("w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    print(f"[Benchmark] Created {len(cases)} frozen QA cases -> {out_path}", flush=True)
    print(f"[Benchmark] Splits: {manifest['by_split']}", flush=True)
    return manifest


if __name__ == "__main__":
    build_benchmark()
