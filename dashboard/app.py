import io,json,re,os
from flask import Flask,request,render_template,send_file,abort
from optimizer.evaluate import CONFIG,OUTPUT,windows
from parallel.multiprocessing_runner import run
from optimizer.routing import compare_routes
from optimizer.pune import route_pune, nx

app=Flask(__name__)

@app.get('/')
@app.get('/map')
def map_page():
    return render_template('pune.html', windows=windows(), default=CONFIG['window'])

@app.post('/api/pune')
def pune_trip():
    try:
        return route_pune(request.get_json())
    except nx.NetworkXNoPath:
        return {'error':'No connected driving route. Try another nearby road.'}, 422
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        return {'error':str(exc) or 'Check the trip inputs.'}, 400
    except FileNotFoundError:
        return {'error':'Pune road data or compiled scorer missing. See README.'}, 503

@app.route('/routes', methods=['GET', 'POST'])
@app.post('/')
def routes():
    profiles = windows()
    size = CONFIG['size']
    nodes = {f'{chr(65+y)}{x+1}': (x,y) for y in range(size) for x in range(size)}
    origin = request.form.get('origin', 'A1')
    destination = request.form.get('destination', f'{chr(64+size)}{size}')
    window = request.form.get('window', CONFIG['window'])
    clock = request.form.get('clock', window[:5])
    workers = request.form.get('workers', '4')
    report = None
    if request.method == 'POST':
        if (origin not in nodes or destination not in nodes or origin == destination
                or window not in profiles or workers not in ('1', '4')
                or not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]', clock)):
            abort(400, 'Choose distinct grid junctions and a valid departure time and demand window.')
        hour, minute = map(int, clock.split(':'))
        report = compare_routes(nodes[origin], nodes[destination], hour*3600+minute*60,
                                profiles[window], int(workers))
    if report is None and window in profiles and origin != destination:
        hour, minute = map(int, clock.split(':'))
        report = compare_routes(nodes[origin], nodes[destination], hour*3600+minute*60,
                                profiles[window], 1)
    return render_template('routes.html', nodes=nodes, size=size, window=window,
                           windows=profiles, origin=origin, destination=destination,
                           clock=clock, workers=workers, report=report,
                           label=lambda node: f'{chr(65+node[1])}{node[0]+1}')

@app.get('/performance')
def performance():
    runs = []
    for path in sorted(OUTPUT.glob('*/report.json'),key=lambda p:p.stat().st_mtime):
        report=json.loads(path.read_text())
        runs.append(dict(mode=report['mode'],window=report['window'],seconds=report['elapsed'],
                         plans=report['history'][-1]['plans'],id=report['id'][:8]))
    return render_template('performance.html',runs=runs)

@app.get('/signals')
def signals():
    ids=[p.parent.name for p in sorted(OUTPUT.glob('*/report.json'),key=lambda f:f.stat().st_mtime,reverse=True)]
    return render_template('index.html',windows=[*windows(),'Synthetic'],default=CONFIG['window'],ids=ids)

@app.post('/run')
def search():
    w=request.form['window']
    mode=request.form['mode']
    if w not in [*windows(),'Synthetic'] or mode not in ('Serial','OpenMP','Processes'):
        abort(400)
    return run(w,4 if mode=='Processes' else 1,4 if mode=='OpenMP' else 1)

@app.get('/data/<uid>/<name>')
def data(uid,name):
    if not re.fullmatch('[a-f0-9]{32}',uid) or name not in ('baseline','optimized','report','chart'):
        abort(404)
    folder=OUTPUT/uid
    if not (folder/'report.json').exists(): abort(404)
    report=json.loads((folder/'report.json').read_text())
    if report['id']!=uid or not report['history'] or any(k not in report for k in ('baseline','optimized')):
        abort(422)
    if name!='chart': return send_file(folder/(name+'.json'))
    from matplotlib.figure import Figure
    fig=Figure(figsize=(8,2.5),tight_layout=True)
    ax=fig.subplots()
    ax.plot([r['generation'] for r in report['history']],[r['fitness'] for r in report['history']],'o-',color='#007962')
    ax.set(xlabel='Generation',ylabel='Best score (lower is better)')
    ax.grid(alpha=.2)
    buf=io.BytesIO()
    fig.savefig(buf,format='png')
    buf.seek(0)
    return send_file(buf,mimetype='image/png')

if __name__=='__main__':
    app.run(port=5050,threaded=False)
