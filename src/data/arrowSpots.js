// Where current arrows may stand (owner, Dec 27: one arrow stood on land at Hoboken). Made by tests/arrow_survey.py, which looked at
// every NOAA current station and every harbor model cell on the real map, at zoom 14, in Standard and in Nautical Chart.
// Only the place an arrow is drawn comes from here. Speeds, directions and names stay NOAA's, for NOAA's own position.
import { nm } from '../util.js';

/** The harbor model grid this list was made for. On any other grid the list says nothing, and the map's own water check decides. */
const GRID = { nx: 160, ny: 138, ox: -74.34327697753906, oy: 40.41712951660156, dx: 0.00354766845703125, dy: 0.003543853759765625 };
/** Model cells whose middle is on land, a pier or a dock in either map style: row:column,column… */
const LAND = '18:21 19:19,20 20:19 21:16,17 23:14,18 25:13 26:23 28:24 30:26 31:25 32:25 33:25,58 34:24,25 35:25 36:25 37:65 39:32,33,34,35,36,114,115 45:40 46:37,94,95,96,97 47:37 48:78 50:37 51:34 52:36,39 53:38,40,81 54:40,80,86 55:40 56:79 58:38,78 59:76 60:39,76 61:76 62:41,42,51,52,53,54,76 63:49,50,57,58,59,60,62,63 64:46,48,52,65,66,67,68,69,76,88 65:72,73,74,89 66:56,90 67:57,72,91 68:71 69:71 70:60,75,76,92 71:73,74,77,78 72:70,71,75,76 73:56,76,80 74:54,55 75:53,64,75,76,93 77:58,65,84,93 78:56,65,96 80:62,85,103,104 81:96,99,100,101,102 82:62,85,86,87,104 83:62 84:62,67 85:104,106 86:62,87 87:68 88:68,93,104 89:51,53,54,55,63,93,104 90:63,89,108 91:50,58,59,60,61,62 92:90 93:70,71,73,90 94:69 95:50,89,90 96:50,91 97:70,91 98:71 99:71,112,114 100:71,113 101:94,116 102:71,118 103:73,96,126 104:72,125,126,137 105:72,73,97,117,123,124 106:72,98,130,131 107:98,128,129,142,145,159 108:74,99 109:85 110:133,139,144,154,155 111:87,88,133,139,152 112:89,131,151 113:87,103,152 114:151 115:86,104,151 116:150 117:105 118:105 119:106 120:88 122:88';
/** Stations whose NOAA position is on land or against the shore: the nearest open water on the same waterway, [lon, lat]. */
const SPOTS = {
  ACT3186: [-73.60008, 41.01639], // Cos Cob Harbor, off Goose Island: 33 m
  ACT3226: [-73.64974, 40.82834], // Hempstead Harbor, off Glenwood Landing: 43 m
  ACT3246: [-73.76487, 40.9], // Echo Bay entrance: 152 m
  ACT3306: [-73.8168, 40.86184], // Hutchinson R., Pelham Highway Bridge: 22 m
  ACT3371: [-73.87496, 40.81519], // Bronx River (1 mile north of Hunts Pt.): 22 m
  ACT3406: [-73.94974, 40.7667], // Roosevelt Is., west of, off 75th Street: 22 m
  ACT3491: [-73.93411, 40.82869], // Macombs Dam Bridge: 87 m
  ACT3496: [-73.9308, 40.8417], // High Bridge: 76 m
  ACT3506: [-73.9117, 40.87398], // Broadway Bridge: 76 m
  ACT3596: [-73.8206, 40.5905], // Beach Channel (bridge): 860 m, set by hand. NOAA's rounded position is on the ocean beach; the channel is on the bay side, at the Cross Bay Bridge
  ACT3656: [-73.96954, 40.80866], // Grants Tomb: 174 m
  ACT3676: [-73.91314, 40.90827], // Mount St. Vincent College, SW of: 456 m
  ACT3721: [-73.96067, 41.36627], // Highland Falls: 503 m
  ACT3726: [-73.95, 41.3925], // West Point, off Duck Island: 833 m. NOAA rounds it to a whole minute (up to 926 m), which put the arrow past the bend, pointing at Constitution Island
  ACT3956: [-74.12496, 40.64064], // Bergen Point, East Reach: 43 m
  ACT3966: [-74.1388, 40.65627], // South Reach, Newark Bay: 130 m
  ACT3971: [-74.09862, 40.73277], // Lincoln Highway Bridge, Hackensack River: 130 m
  ACT3976: [-74.11721, 40.7333], // Lincoln Highway Bridge, Passaic River: 43 m
  NYH1931: [-73.88305, 40.5715], // Marine Parkway Bridge, Rockaway Inlet: 54 m
  NYH1932: [-74.29124, 40.50927], // Raritan River Entrance, Victory Bridge: 54 m
};

const same = (g) => g && Object.keys(GRID).every((k) => Math.abs(g[k] - GRID[k]) < 1e-6);
let land = null;
/** Numbers (row × nx + column) of the model cells an arrow is never drawn for. */
export function cellsOnLand(g) {
  if (!same(g)) return new Set();
  return land ||= new Set(LAND.split(' ').filter(Boolean).flatMap((row) => { const [r, cs] = row.split(':'); return cs.split(',').map((c) => +r * GRID.nx + +c); }));
}
/** Where a station's arrow belongs: its checked spot on the water, or NOAA's position when that is on open water. */
export const spotOf = (s) => SPOTS[s.id] || [s.lon, s.lat];

/** Islands too small for the street map to draw zoomed out, next to a station: middle, and how far to stay off it in nautical miles. An
 *  arrow given a little room from the shore must not land on one (Hell Gate's did, on the chart at zoom 10.4, Dec 29). */
const ISLETS = [{ lat: 40.7804, lon: -73.9389, off: 0.07 }]; // Mill Rock
export const onIslet = (p) => ISLETS.some((i) => nm(i, p) < i.off);
