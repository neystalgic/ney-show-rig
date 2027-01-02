import copy, json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import apply_rolly_zones as a
cfg = json.load(open(os.path.join(a.RIG, 'dmx', 'config', 'heads_config.json')))
store = {'cfg': copy.deepcopy(cfg), 'posts': []}
def fget(base): return copy.deepcopy(store['cfg'])
def fpost(base, body):
    store['posts'].append(body); store['cfg']['heads'][body['head']]['avoid'] = body['avoid']; return {}
a.get, a.post = fget, fpost
tmp = tempfile.mkdtemp(); os.makedirs(os.path.join(tmp, 'dmx', 'config')); a.RIG = tmp
f = []
if a.main(['--check']) != 0 or store['posts']: f.append('check changes nothing')
if a.main([], ask=lambda q: 'n') != 0 or store['posts']: f.append('no = nothing')
r = a.main([], ask=lambda q: 'y')
h = store['cfg']['heads']
if r != 0 or len(h[3]['avoid']) != 3 or h[4]['avoid'] != []: f.append('apply')
if [x['head'] for x in store['posts']] != [3, 4]: f.append('only head 4 + spot 1 touched')
if h[3].get('tilt_max_deg') != cfg['heads'][3].get('tilt_max_deg') or h[4].get('tilt_max_deg') != 30.0: f.append('lean caps unchanged')
if any(h[i] != cfg['heads'][i] for i in (0, 1, 2, 5)): f.append('other fixtures untouched')
if not os.listdir(os.path.join(tmp, 'dmx', 'config_backups')): f.append('backup written')
print('apply tests:', 'all passed' if not f else f)
