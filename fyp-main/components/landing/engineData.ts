/** Geometry for the hero engine drawing, kept apart from the components that draw it. */

import type { Text3 } from "@/hooks/useLanguage";

export type EnginePart = { id: string; name: Text3; question: Text3; x: number; y: number; lx: number; ly: number };

// x/y: the point on the drawing, lx/ly: where its label sits.
export const ENGINE_PARTS: EnginePart[] = [
  { id: "plugs", name: { en: "Spark plugs", ur: "سپارک پلگ", ru: "Spark plugs" }, question: { en: "How do I inspect and test spark plugs?", ur: "اسپارک پلگ کا معائنہ اور ٹیسٹ کیسے کریں؟", ru: "Spark plugs ka muainah aur test kaise karein?" }, x: 372, y: 140, lx: 250, ly: 62 },
  { id: "coil", name: { en: "Ignition coil", ur: "اگنیشن کوائل", ru: "Ignition coil" }, question: { en: "How do I test an ignition coil?", ur: "اگنیشن کوائل کیسے ٹیسٹ کریں؟", ru: "Ignition coil kaise test karein?" }, x: 660, y: 96, lx: 498, ly: 40 },
  { id: "switch", name: { en: "Ignition switch", ur: "اگنیشن سوئچ", ru: "Ignition switch" }, question: { en: "How does the ignition system work?", ur: "اگنیشن سسٹم کیسے کام کرتا ہے؟", ru: "Ignition system kaise kaam karta hai?" }, x: 862, y: 96, lx: 872, ly: 40 },
  { id: "fuses", name: { en: "Fuse box", ur: "فیوز باکس", ru: "Fuse box" }, question: { en: "What does a fuse do and how do I test one?", ur: "فیوز کیا کرتا ہے اور اسے کیسے ٹیسٹ کریں؟", ru: "Fuse kya karta hai aur ise kaise test karein?" }, x: 1040, y: 178, lx: 1078, ly: 108 },
  { id: "battery", name: { en: "Battery", ur: "بیٹری", ru: "Battery" }, question: { en: "How do I test a car battery?", ur: "کار کی بیٹری کیسے ٹیسٹ کریں؟", ru: "Car ki battery kaise test karein?" }, x: 1030, y: 320, lx: 1078, ly: 452 },
  { id: "starter", name: { en: "Starter motor", ur: "سٹارٹر موٹر", ru: "Starter motor" }, question: { en: "The starter clicks but the engine will not crank. What should I check?", ur: "سٹارٹر کلک کرتا ہے مگر انجن نہیں گھومتا۔ کیا چیک کروں؟", ru: "Starter click karta hai magar engine nahin ghoomta. Kya check karun?" }, x: 892, y: 448, lx: 836, ly: 534 },
  { id: "alternator", name: { en: "Alternator", ur: "آلٹرنیٹر", ru: "Alternator" }, question: { en: "How do I check if the alternator is charging?", ur: "آلٹرنیٹر چارج کر رہا ہے یا نہیں، کیسے چیک کریں؟", ru: "Alternator charge kar raha hai ya nahin, kaise check karein?" }, x: 190, y: 215, lx: 34, ly: 108 },
];

export const CYLINDERS = [372, 468, 564, 660];

export const WIRES = [
  "M990 262V232H950V448H920", // battery to starter
  "M990 262V214H1000V196", // battery to fuse box
  "M1000 160V96H884", // fuse box to ignition switch
  "M840 96H694", // switch to coil
  "M862 118V300H930V425H904", // switch to starter solenoid
  "M222 178V120H300V76H770V212H990V262", // alternator charging lead
  "M1075 262V236H1140V470H610V442", // earth to block
];

export const LEADS = CYLINDERS.map((x, i) => `M${636 + i * 16} 118C${636 + i * 16} 150 ${x} 100 ${x} 134`);

export const VIEWBOX = "0 0 1200 570";
