// Where buoys, lights and bridges are, so that a Coast Guard notice can be matched to a launch. A notice names an aid by its
// Light List number and seldom prints a position. Rough on purpose: good to about a mile, for "within 5 miles", never for a map.
//
// AIDS: [first number, last number, latitude, longitude]. Light List numbers run along the shore, so neighbours share a row.
// Source: NOAA's copy of the Coast Guard Light List (coast.noaa.gov, Hosted/AtoNs), read Dec 27, 2026, every aid between
// 40.41 and 40.97 N, 73.66 and 74.35 W. A row with a pattern instead of a position is a stretch outside the city's waters:
// the notice must also name that water, or its number and its name disagree and it is not placed by the number.
export const AIDS = [
  [19000, 21335, /sound|connecticut|conn\b|harbor|island|rock|reef|point/i], [21336, 21400, 40.97, -73.56], [21405, 21415, 40.96, -73.66], [21420, 21422, 40.907, -73.648],
  [21425, 21430, 40.93, -73.695], [21435, 21475, 40.877, -73.734], [21480, 21500, 40.85, -73.753], [21505, 21520, 40.814, -73.785],
  [21521, 25124, /sound|connecticut|conn\b|harbor|river|island/i], [25125, 25185, 41.032, -73.513], [25195, 25320, 41.022, -73.54], [25325, 25475, 41.0, -73.6],
  [25480, 25530, 41.003, -73.63], [25535, 25559, 40.983, -73.66], [25560, 25579.9, 40.948, -73.68], [25580, 25600, 40.93, -73.715],
  [25605, 25655, 40.941, -73.724], [25660, 25710.9, 40.945, -73.698], [25715, 25730, 40.913, -73.736], [25735, 25770, 40.912, -73.745],
  [25775, 25840, 40.898, -73.767], [25845, 25845, 40.876, -73.767], [25850, 25885, 40.863, -73.777], [25890, 25965, 40.882, -73.779],
  [25970, 25995, 40.841, -73.794], [26000, 26010, 40.836, -73.804], [26015, 26060, 40.863, -73.815], [26061, 26864, /sound|harbor|bay|island|port/i],
  [26865, 27045, 40.885, -73.525], [27047, 27047, 40.879, -73.658], [27050, 27055, 40.872, -73.706], [27060, 27110, 40.848, -73.661],
  [27115, 27150, 40.83, -73.716], [27155, 27165, 40.816, -73.765], [27170, 27170, 40.798, -73.776], [27180, 27185, 40.784, -73.76],
  [27200, 27210, 40.795, -73.785], [27215, 27216, 40.802, -73.82], [27220, 27235, 40.798, -73.86], [27240, 27270, 40.801, -73.897],
  [27275, 27280, 40.793, -73.909], [27285, 27300, 40.78, -73.936], [27305, 27315, 40.745, -73.965], [27325, 27335, 40.7235, -73.9645],
  [27337, 27337, 40.7085, -73.9945], [27340, 27375, 40.698, -74.01], [27410, 27455, 40.812, -73.843], [27460, 27485, 40.786, -73.859],
  [27490, 27545, 40.769, -73.851], [27546, 27547.2, 40.788, -73.867], [27547.3, 27547.9, 40.769, -73.852], [27550, 27580, 40.805, -73.866],
  [27590, 27639, 40.79, -73.893], [27640, 27650, 40.793, -73.901], [27651, 27653.1, 40.779, -73.886], [27653.2, 27653.9, 40.781, -73.866],
  [27654, 27654.9, 40.7655, -73.857], [27655, 31494, /inlet|bay|channel|island|river|creek|montauk|peconic/i],
  [31495, 31550, 40.584, -73.762], [31555, 31565, 40.596, -73.737], [31575, 31585, 40.591, -73.7], [31590, 31745, 40.613, -73.696],
  [31750, 31965, 40.615, -73.676], [31970, 32075, 40.61, -73.665], [32076, 34209, /inlet|bay|channel|island|river|creek/i],
  [34210, 34225, 40.536, -73.944], [34230, 34250, 40.557, -73.94], [34255, 34265, 40.565, -73.923], [34270, 34285, 40.5715, -73.893],
  [34290, 34290, 40.548, -73.958], [34295, 34320, 40.576, -73.913], [34325, 34380, 40.574, -73.932], [34385, 34400, 40.582, -73.86],
  [34405, 34430, 40.589, -73.825], [34431, 34465, 40.6, -73.803], [34470, 34490, 40.612, -73.777], [34495, 34550, 40.624, -73.762],
  [34555, 34590, 40.617, -73.808], [34593, 34605, 40.644, -73.818], [34610, 34610, 40.618, -73.776], [34615, 34630, 40.591, -73.861],
  [34635, 34655, 40.601, -73.841], [34665, 34665, 40.611, -73.881], [34670, 34670, 40.586, -73.872], [34675, 34705, 40.605, -73.882],
  [34710, 34730, 40.618, -73.889], [34735, 34750, 40.634, -73.872], [34755, 34781, 40.643, -73.84], [34785, 34785, 40.458, -73.837],
  [34790, 34790, 40.538, -74.043], [34795, 34795, 40.576, -74.141], [34796, 34807, 40.48, -73.897], [34815, 34835, 40.507, -73.964],
  [34840, 34875, 40.525, -74.005], [34880, 34895, 40.545, -74.027], [34903, 34920, 40.575, -74.029], [34925, 34935, 40.612, -74.053],
  [34945, 34965, 40.641, -74.065], [34970, 34985, 40.658, -74.058], [34990, 34995, 40.678, -74.04], [35005, 35006.9, 40.698, -74.04],
  [35010, 35015, 40.693, -74.018], [35030, 35030, 40.558, -74.107], [35035, 35035, 40.576, -74.141], [35040, 35040, 40.462, -74.002],
  [35045, 35050, 40.4935, -73.98], [35055, 35070, 40.506, -74.01], [35075, 35080, 40.519, -74.034], [35085, 35115, 40.46, -73.948],
  [35120, 35140, 40.487, -73.99], [35145, 35192, 40.478, -74.018], [35195, 35210, 40.481, -74.048], [35215, 35250, 40.509, -74.043],
  [35255, 35265, 40.537, -74.039], [35285, 35307, 40.566, -73.976], [35310, 35330, 40.568, -74.005], [35335, 35390, 40.587, -74.012],
  [35395, 35395, 40.512, -74.099], [35450, 35517, 40.533, -74.138], [35520, 35525, 40.469, -74.036], [35560, 35590, 40.426, -74.058],
  [35595, 35597.9, 40.419, -74.028], [35610, 35688, 40.456, -74.048], [35690, 35725, 40.446, -74.078], [35740, 35775, 40.415, -74.001],
  [35776, 36109, /shrewsbury|navesink/i], [36110, 36120, 40.4805, -74.064], [36125, 36135, 40.489, -74.102], [36140, 36155, 40.498, -74.139],
  [36160, 36185, 40.505, -74.175], [36190, 36250, 40.503, -74.212], [36260, 36288.9, 40.494, -74.238], [36290, 36319, 40.493, -74.249],
  [36320, 36355, 40.486, -74.245], [36360, 36360, 40.484, -74.126], [36370, 36370, 40.474, -74.184], [36375, 36405, 40.444, -74.2],
  [36415, 36420, 40.465, -74.257], [36425, 36440, 40.486, -74.256], [36445, 36520, 40.5, -74.31], [36521, 36584, /raritan/i],
  [36585, 36620, 40.499, -74.264], [36625, 36635, 40.523, -74.247], [36640, 36645, 40.553, -74.254], [36650, 36705, 40.536, -74.252],
  [36725, 36755, 40.551, -74.247], [36760, 36785, 40.558, -74.222], [36786, 36805, 40.578, -74.211], [36815, 36840, 40.6, -74.202],
  [36845, 36865, 40.627, -74.204], [36870, 36880, 40.634, -74.045], [36885, 36889.9, 40.651, -74.028], [36890, 36895, 40.669, -74.022],
  [36955, 36955, 40.667, -74.03], [36960, 36960, 40.651, -74.04], [36965, 36965, 40.665, -74.008], [36975, 36995, 40.685, -74.017],
  [37000, 37031, 40.656, -74.074], [37032, 37038, 40.669, -74.062], [37039, 37055, 40.677, -74.051], [37100, 37115, 40.658, -74.063],
  [37145, 37155, 40.665, -74.084], [37180, 37185, 40.675, -74.09], [37190, 37208.9, 40.674, -74.06], [37209, 37209.9, 40.69, -74.083],
  [37210, 37247.9, 40.689, -74.046], [37250, 37255, 40.654, -74.089], [37261, 37280, 40.65, -74.081], [37285, 37285, 40.646, -74.107],
  [37286, 37325, 40.643, -74.134], [37327, 37345, 40.643, -74.155], [37350, 37382, 40.645, -74.174], [37385, 37425, 40.651, -74.149],
  [37427, 37428, 40.652, -74.088], [37430, 37440, 40.664, -74.139], [37445, 37510, 40.682, -74.133], [37515, 37570, 40.706, -74.115],
  [37575, 37590, 40.747, -74.084], [37595, 37605, 40.79, -74.076], [37610, 37620, 40.818, -74.035], [37625, 37630, 40.715, -74.1215],
  [37655, 37660, 40.71, -74.033], [37661, 37661.9, 40.73, -74.026], [37663, 37663.9, 40.7544, -74.011], [37665, 37665, 40.788, -73.998],
  [37666, 37668, 40.849, -73.951], [37669, 37670, 40.891, -73.925], [37675, 37675, 40.968, -73.903],
  [37676, 39499, /hudson|peekskill|haverstraw|tappan|rondout|catskill|albany|esopus|saugerties|wappinger|newburgh/i],
];

// BRIDGES: pattern, name to show, latitude, longitude (NOAA ENC, the project's own chart file).
// Greenpoint, Spuyten Duyvil, Pelham Bay and South Channel are not named on that chart: they are placed beside the bridges they
// stand next to. No position means outside the city's waters. One pattern per bridge, since a notice can name two.
export const BRIDGES = [
  [/pulaski/i, 'Pulaski Bridge', 40.7395, -73.9527], [/borden/i, 'Borden Avenue Bridge', 40.7391, -73.9427], [/hunters? point/i, 'Hunters Point Avenue Bridge', 40.7409, -73.9407],
  [/kosciuszko/i, 'Kosciuszko Bridge', 40.7279, -73.9286], [/grand (st|ave)/i, 'Grand Street Bridge', 40.7165, -73.9228], [/metropolitan/i, 'Metropolitan Avenue Bridge', 40.7143, -73.931],
  [/brooklyn bridge/i, 'Brooklyn Bridge', 40.7073, -73.9981], [/manhattan bridge/i, 'Manhattan Bridge', 40.7088, -73.9913], [/williamsburg/i, 'Williamsburg Bridge', 40.7143, -73.9738],
  [/queensboro|ed koch/i, 'Queensboro Bridge', 40.7587, -73.9584], [/hell gate/i, 'Hell Gate Bridge', 40.7834, -73.923], [/triborough|kennedy|rfk/i, 'Triborough Bridge', 40.8, -73.9267],
  [/whitestone exp/i, 'Whitestone Expressway Bridge', 40.766, -73.839], [/whitestone(?! exp)/i, 'Bronx-Whitestone Bridge', 40.7992, -73.8277], [/throgs/i, 'Throgs Neck Bridge', 40.8, -73.7935], [/willis/i, 'Willis Avenue Bridge', 40.8032, -73.9297],
  [/149th/i, '149th Street Bridge', 40.8196, -73.9326], [/high bridge/i, 'High Bridge', 40.8424, -73.9309], [/broadway/i, 'Broadway Bridge', 40.8734, -73.9116], [/henry hudson/i, 'Henry Hudson Bridge', 40.8782, -73.9217],
  [/george washington/i, 'George Washington Bridge', 40.853, -73.9586], [/verraz/i, 'Verrazzano-Narrows Bridge', 40.6058, -74.0474], [/bayonne/i, 'Bayonne Bridge', 40.6417, -74.1425], [/goethals/i, 'Goethals Bridge', 40.6362, -74.1988],
  [/outerbridge/i, 'Outerbridge Crossing', 40.5247, -74.25], [/lehigh/i, 'Lehigh Valley Lift Bridge', 40.6965, -74.1142], [/cross bay/i, 'Cross Bay Bridge', 40.5918, -73.8196], [/gil[ -]?hodges|marine park/i, 'Gil Hodges Memorial Bridge', 40.5778, -73.887],
  [/pelham p/i, 'Pelham Parkway Bridge', 40.862, -73.8159], [/hutchinson river p/i, 'Hutchinson River Parkway Bridge', 40.8689, -73.8213], [/boston post/i, 'Boston Post Road Bridge', 40.888, -73.8237], [/bruckner/i, 'Bruckner Boulevard Bridge', 40.8228, -73.8841],
  [/greenpoint/i, 'Greenpoint Avenue Bridge', 40.7335, -73.941], [/spuyten duyvil (rail|rr|swing|br)/i, 'Spuyten Duyvil Railroad Bridge', 40.878, -73.925], [/pelham bay (rail|rr|br)/i, 'Pelham Bay Railroad Bridge', 40.862, -73.8155],
  [/south channel subway/i, 'South Channel Subway Bridge', 40.592, -73.815],
  [/newburgh/i, 'Newburgh-Beacon Bridge', null, null], [/bear mountain/i, 'Bear Mountain Bridge', null, null], [/tappan|cuomo/i, 'Tappan Zee Bridge', null, null],
];

// WATERS: used only when a notice gives neither a position, a known number nor a known bridge. Points along the water. short:
// the water is small enough for its name to place a notice. Otherwise the name is a hint, and the card says so.
export const WATERS = [
  [/newtown creek/i, true, [[40.737, -73.955], [40.716, -73.924]]], [/gowanus/i, true, [[40.667, -74.008], [40.678, -73.99]]], [/erie basin|red hook/i, true, [[40.67, -74.017]]], [/buttermilk/i, true, [[40.687, -74.012]]],
  [/harlem river/i, true, [[40.8, -73.93], [40.842, -73.931], [40.874, -73.915]]], [/spuyten/i, true, [[40.878, -73.925]]], [/bronx river/i, true, [[40.812, -73.868], [40.84, -73.876]]],
  [/flushing/i, true, [[40.78, -73.857], [40.762, -73.845]]], [/little neck/i, true, [[40.785, -73.76]]], [/eastchester|hutchinson/i, true, [[40.863, -73.815]]], [/westchester creek/i, true, [[40.812, -73.843]]],
  [/new rochelle|glen island/i, true, [[40.89, -73.777]]], [/mamaroneck/i, true, [[40.941, -73.724]]], [/kill van kull/i, true, [[40.65, -74.08], [40.643, -74.134]]], [/newark bay/i, true, [[40.651, -74.149], [40.69, -74.13]]],
  [/arthur kill/i, true, [[40.523, -74.247], [40.578, -74.211], [40.627, -74.204]]], [/passaic/i, true, [[40.715, -74.12], [40.75, -74.16]]], [/hackensack/i, true, [[40.72, -74.1], [40.755, -74.085], [40.79, -74.07]]],
  [/raritan river/i, true, [[40.49, -74.27], [40.5, -74.31]]], [/raritan bay/i, true, [[40.49, -74.1], [40.5, -74.21]]], [/sandy hook/i, true, [[40.47, -74.02]]], [/ambrose/i, true, [[40.507, -73.964], [40.545, -74.027]]],
  [/coney island/i, true, [[40.567, -73.99]]], [/gravesend/i, true, [[40.587, -74.01]]], [/narrows/i, true, [[40.608, -74.045]]], [/rockaway/i, true, [[40.56, -73.93], [40.575, -73.88]]],
  [/jamaica bay/i, false, [[40.591, -73.861], [40.605, -73.882], [40.6, -73.803], [40.643, -73.84]]], [/upper bay/i, false, [[40.641, -74.055], [40.678, -74.035]]], [/lower bay/i, false, [[40.525, -74.02], [40.56, -74.03]]],
  [/east river/i, false, [[40.702, -74.003], [40.712, -73.975], [40.745, -73.965], [40.776, -73.941], [40.795, -73.915], [40.803, -73.87], [40.8, -73.83], [40.8, -73.79]]],
  [/hudson/i, false, [[40.705, -74.02], [40.73, -74.017], [40.757, -74.008], [40.8, -73.98], [40.853, -73.95], [40.91, -73.91]]],
];
// Named places outside the city's waters.
export const ELSEWHERE = /albany|troy|selkirk|livingston ave|catskill|kingston|saugerties|poughkeepsie|newburgh|beacon|peekskill|haverstraw|tappan|shrewsbury|navesink|manasquan|shark river|barnegat|fire island|jones inlet|shinnecock|moriches|montauk|peconic|connecticut|new haven|new london|bridgeport|norwalk|stamford|port jefferson|mount sinai|race rock|block island|gardiners|huntington|oyster bay/i;
