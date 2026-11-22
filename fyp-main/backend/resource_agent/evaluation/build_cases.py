"""Author the paired benchmark before examining model answers. No translation code."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# Four equivalent versions per intent; reference and rubric are never shown to models.
SCENARIOS = [
    ("battery_drain", "Find a lesson on diagnosing a car battery that goes flat overnight while the engine is off.",
     "گاڑی بند کھڑی ہو تو رات بھر میں بیٹری بیٹھ جاتی ہے۔ اس کی وجہ جانچنے کا سبق چاہیے۔",
     "Gaari band khari ho to raat bhar mein battery baith jati hai. Iski wajah check karne ka lesson chahiye.",
     "Car ki battery overnight drain hoti hai jab engine off ho. Diagnosis ki video chahiye.",
     [["battery"], ["overnight", "parked", "engine is off", "engine off", "parasitic", "turned off"]],
     [["battery"], ["parasitic", "draw", "drain"]]),
    ("charging", "Find a lesson on checking the charging system when the battery warning light stays on with the engine running.",
     "انجن چل رہا ہو تب بھی بیٹری کی وارننگ لائٹ جلتی رہتی ہے۔ چارجنگ سسٹم چیک کرنے کا سبق چاہیے۔",
     "Engine chal raha ho tab bhi battery ki warning light jalti rehti hai. Charging system check karne ka lesson chahiye.",
     "Engine running hai lekin battery warning light on rehti hai. Charging system testing ka lesson chahiye.",
     [["charging", "alternator"], ["warning", "light"], ["running", "on"]],
     [["alternator", "charging system"], ["test", "diagnos", "check", "inspect"]]),
    ("starter", "Find a lesson on diagnosing a starter that clicks but does not crank the engine.",
     "سٹارٹر سے ٹک ٹک کی آواز آتی ہے لیکن انجن گھومتا نہیں۔ خرابی جانچنے کا سبق چاہیے۔",
     "Self se tik tik ki awaz aati hai lekin engine ghoomta nahi. Kharabi check karne ka lesson chahiye.",
     "Starter click karta hai but engine crank nahi hota. Troubleshooting ki video chahiye.",
     [["starter", "starting"], ["click"], ["not crank", "doesn't crank", "won't crank", "no crank", "not turn", "does not crank", "does not turn"]],
     [["starter", "starting"], ["click", "no crank", "not crank", "won't crank", "not turn"]]),
    ("fuse", "Find a lesson on diagnosing a car fuse that repeatedly blows, rather than fitting a higher-rated fuse.",
     "گاڑی کا فیوز بار بار اڑ جاتا ہے۔ زیادہ ایمپیئر کا فیوز لگانے کے بجائے اصل خرابی جانچنے کا سبق چاہیے۔",
     "Gaari ka fuse baar baar urr jata hai. Zyada ampere ka fuse lagane ke bajaye asal kharabi check karne ka lesson chahiye.",
     "Car fuse repeatedly blow hota hai. Higher amp fuse lagane ke bajaye root cause diagnosis ka lesson chahiye.",
     [["fuse"], ["repeated", "keeps", "again", "frequent"], ["rather than", "instead", "without", "not", "avoid"]],
     [["fuse"], ["blow", "blown", "short circuit", "overload"]]),
    ("relay", "Find a lesson on testing a four-pin automotive relay's coil and contacts with a multimeter.",
     "ملٹی میٹر سے گاڑی کی چار پن والی ریلے کی کوائل اور کانٹیکٹس چیک کرنے کا سبق چاہیے۔",
     "Multimeter se gaari ki chaar pin wali relay ki coil aur contacts check karne ka lesson chahiye.",
     "Four-pin automotive relay ki coil aur contacts ko multimeter se test karna hai. Tutorial chahiye.",
     [["relay"], ["multimeter", "multi-meter"], ["coil"], ["contact"], ["four", "4"]],
     [["relay"], ["coil", "contact", "terminal"], ["test", "multimeter"]]),
    ("voltage_drop", "Find a lesson on measuring voltage drop across a car's ground cable while cranking the engine.",
     "انجن کو سٹارٹ کرتے وقت گاڑی کی ارتھ کیبل پر وولٹیج ڈراپ ناپنے کا سبق چاہیے۔",
     "Engine ko start karte waqt gaari ki earth cable par voltage drop naapne ka lesson chahiye.",
     "Cranking ke waqt car ground cable ka voltage drop measure karna hai. Practical lesson chahiye.",
     [["voltage drop"], ["ground", "earth", "negative"], ["crank", "start"]],
     [["voltage drop"], ["ground", "earth", "negative"], ["crank", "start", "battery"]]),
    ("ohms_law", "Find a beginner lesson on using Ohm's law to calculate current for a 12-volt supply and a 6-ohm resistance.",
     "اوہم کے قانون سے بارہ وولٹ کی سپلائی اور چھ اوہم کی مزاحمت کے لیے کرنٹ نکالنے کا ابتدائی سبق چاہیے۔",
     "Ohm ke qanoon se barah volt ki supply aur chhay ohm ki resistance ke liye current nikalne ka basic lesson chahiye.",
     "Ohm's law use karke 12V supply aur 6 ohm resistance ka current calculate karna seekhna hai. Beginner lesson chahiye.",
     [["ohm"], ["current"], ["12", "twelve"], ["6", "six"]],
     [["ohm"], ["current"], ["voltage", "volt"], ["resistance", "resistor"]]),
    ("series_parallel", "Find a beginner lesson comparing current and voltage in series and parallel circuits.",
     "سیریز اور پیرالل سرکٹس میں کرنٹ اور وولٹیج کا فرق سمجھنے کے لیے ابتدائی سبق چاہیے۔",
     "Series aur parallel circuits mein current aur voltage ka farq samajhne ke liye basic lesson chahiye.",
     "Series vs parallel circuits mein current aur voltage ka difference samajhna hai. Beginner tutorial chahiye.",
     [["series"], ["parallel"], ["current"], ["voltage"]],
     [["series"], ["parallel"], ["current"], ["voltage"]]),
    ("diode", "Find a lesson on testing a diode in both directions using a multimeter's diode mode.",
     "ملٹی میٹر کے ڈائیوڈ موڈ سے ڈائیوڈ کو دونوں سمتوں میں چیک کرنے کا سبق چاہیے۔",
     "Multimeter ke diode mode se diode ko dono simton mein check karne ka lesson chahiye.",
     "Multimeter diode mode mein diode ko forward aur reverse direction mein test karna hai. Lesson chahiye.",
     [["diode"], ["multimeter", "multi-meter"], ["both", "forward", "reverse", "two directions"]],
     [["diode"], ["multimeter", "multi meter", "meter"], ["forward", "reverse", "direction", "polarity"]]),
    ("headlamp", "Find a lesson on tracing a car headlamp circuit fault when the bulb is good but the lamp does not light.",
     "گاڑی کی ہیڈ لائٹ کا بلب ٹھیک ہے لیکن لائٹ نہیں جلتی۔ سرکٹ کی خرابی ڈھونڈنے کا سبق چاہیے۔",
     "Gaari ki headlight ka bulb theek hai lekin light nahi jalti. Circuit ki kharabi dhoondne ka lesson chahiye.",
     "Headlight bulb good hai but lamp on nahi hota. Car wiring circuit troubleshooting ka lesson chahiye.",
     [["headlight", "headlamp", "head light", "head lamp"], ["bulb"], ["good", "working", "fine", "functional", "intact", "okay", "ok"]],
     [["headlight", "headlamp", "head light", "head lamp"], ["circuit", "wiring", "wire"], ["test", "check", "diagnos", "troubleshoot"]]),
]


def build():
    cases = []
    for intent, en, ur, roman, mixed, translation_groups, evidence_groups in SCENARIOS:
        for language, query in zip(("english", "urdu", "roman_urdu", "mixed"), (en, ur, roman, mixed)):
            cases.append({"id": f"{intent}_{language}", "intent": intent, "language": language,
                          "query": query, "reference_english": en,
                          "translation_groups": translation_groups,
                          "evidence_groups": evidence_groups})
    return cases


if __name__ == "__main__":
    path = ROOT / "cases.json"
    if path.exists():
        raise SystemExit("Refusing to overwrite an existing benchmark corpus.")
    path.write_text(json.dumps(build(), ensure_ascii=False, indent=2) + "\n")
    print("Created 40 paired questions: 10 intents × 4 language forms.")
