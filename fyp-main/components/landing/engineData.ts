/** Geometry for the hero engine drawing, kept apart from the components that draw it. */

export type EnginePart = { id: string; name: string; x: number; y: number; lx: number; ly: number };

// x/y: the point on the drawing, lx/ly: where its label sits.
export const ENGINE_PARTS: EnginePart[] = [
  { id: "plugs", name: "Spark plugs", x: 372, y: 140, lx: 250, ly: 62 },
  { id: "coil", name: "Ignition coil", x: 660, y: 96, lx: 498, ly: 40 },
  { id: "switch", name: "Ignition switch", x: 862, y: 96, lx: 872, ly: 40 },
  { id: "fuses", name: "Fuse box", x: 1040, y: 178, lx: 1078, ly: 108 },
  { id: "battery", name: "Battery", x: 1030, y: 320, lx: 1078, ly: 452 },
  { id: "starter", name: "Starter motor", x: 892, y: 448, lx: 836, ly: 534 },
  { id: "alternator", name: "Alternator", x: 190, y: 215, lx: 34, ly: 108 },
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
