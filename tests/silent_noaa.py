"""Look only: the station check when NOAA does not answer. test: this test gets no speeds for two main stations. app: NOAA's replies to the app for two stations are cut off.
wrong: the app shows 0.3 kt too much at one station, which must still be found. Usage: python ../look/tests/silent_noaa.py test|app|wrong"""
import asyncio, sys
sys.path.insert(0, 'tests'); MODE = sys.argv[1]; sys.argv = sys.argv[:1]
import station_check as C
if MODE == 'test':
    real = C.noaa; C.noaa = lambda s, t0: None if s['id'] in ('NYH1904', 'NYH1920') else real(s, t0)
elif MODE == 'app':
    opened = C.open_app
    async def cut(pg, *a, **k):
        await pg.route(lambda u: 'datagetter' in u and 'currents_predictions' in u and any(i in u for i in ('NYH1904', 'ACT3491')), lambda r: r.abort()); return await opened(pg, *a, **k)
    C.open_app = cut
else: C.READ = C.READ.replace("text:l?l.textContent:''", "text:l?(o.s.id==='NYH1904'?(parseFloat(l.textContent.replace('<',''))+.3).toFixed(1)+' kt':l.textContent):''")
try: asyncio.run(C.main())
except SystemExit as e: print('THE CHECK WOULD END WITH', e.code)
