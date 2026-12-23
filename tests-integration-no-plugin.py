"""Integration tests for profile/hooks behavior without plugin-specific suites.
Run: python -m pip install -r requirements-test.txt && python tests-integration-no-plugin.py
The DOM and script loader are simulated; this is not a browser E2E test.
"""
from pathlib import Path
import re
import quickjs

ROOT = Path(__file__).resolve().parent
HTML = (ROOT / "index.html").read_text(encoding="utf-8")
APP = re.findall(r"<script>(.*?)</script>", HTML, re.S)[0]
APP = APP.replace(
    "const hot=window.claude?.hot;",
    "globalThis.TEST={boot,loadExample,previewLoad,commitPendingLoad,filter:filtered,renderFiltered,index,hasMix,getPending:()=>pendingLoad,getRows:()=>rows,getVisible:()=>viewRows,getHooks:()=>VisorHooks,getLS:()=>LS,setFilters:x=>{F={...F,...x}},getFilters:()=>F,getModes:()=>locationModes}; return;\nconst hot=window.claude?.hot;",
)

PRELUDE = r'''
const els={};function element(s){if(!els[s])els[s]={value:'',textContent:'',hidden:false,innerHTML:'',open:true,dataset:{},classList:{toggle(){}},addEventListener(type,fn){this['on'+type]=fn},replaceChildren(){this.options=[]},appendChild(n){(this.options||(this.options=[])).push(n)},setAttribute(){},scrollIntoView(){},focus(){}};return els[s]}
globalThis.document={querySelector:element,querySelectorAll:()=>[],addEventListener(){},createElement(){return {set src(v){this._src=v},get src(){return this._src},set async(v){},set onload(v){this._load=v},set onerror(v){this._error=v}}},head:{appendChild(n){globalThis.pluginNode=n;setTimeout(()=>{if(n._error)n._error()},0)}}};
globalThis.URLSearchParams=class{constructor(q){this.q=q}get(k){let m=this.q.match(new RegExp('(?:\\?|&)'+k+'=([^&]*)'));return m?decodeURIComponent(m[1]):null}};
globalThis.location={search:'?perfil=alpha'};globalThis.window={};globalThis.navigator={};globalThis.requests=[];
const csv='Cuenta,Ubicación,SKU,Almacén,Cantidad\na,MA01A1,S1,Saldos,2\nb,MA01A1,S2,Merma,1\na,MA02A1,S3,Saldos,3';
globalThis.fetch=async url=>{requests.push(url);if(url.includes('-alpha'))return {status:404,ok:false};return {status:200,ok:true,text:async()=>csv}};
globalThis.console={error(){globalThis.errors=(globalThis.errors||0)+1},info(){globalThis.infos=(globalThis.infos||0)+1}};
globalThis.localStorage={data:{},setItem(k,v){if(this.fail)throw new Error('full');this.data[k]=v},getItem(k){return this.data[k]??null},removeItem(k){delete this.data[k]},key(i){return Object.keys(this.data)[i]??null},get length(){return Object.keys(this.data).length}};
globalThis.setTimeout=()=>1;globalThis.clearTimeout=()=>{};globalThis.confirm=()=>true;
'''

def env(query="?perfil=alpha"):
    c = quickjs.Context()
    c.eval(PRELUDE.replace("search:'?perfil=alpha'", "search:" + repr(query)))
    c.eval(APP)
    return c

def flush(c):
    while c.execute_pending_job():
        pass

def test_plugin_absent():
    c = env()
    assert c.eval("pluginNode.src==='https://apantle.github.io/inventario-plugins/js/alpha.js'")
    c.eval("pluginNode._error()")
    c.eval("TEST.boot({});TEST.loadExample()")
    flush(c)
    assert c.eval("requests.join('|')") == "datos-ejemplo-alpha.csv|datos-ejemplo.csv"
    assert c.eval("TEST.getHooks().applyFilter('unknown',false,{})===false")
    assert c.eval("TEST.getPending().rows.length===3 && TEST.getPending().visibleRows.length===3")
    assert c.eval("globalThis.errors===undefined && globalThis.infos===undefined")
    c.eval("TEST.commitPendingLoad()")
    assert c.eval("TEST.getVisible().length===3")
    assert c.eval("JSON.parse(localStorage.data['visorinv.perfil.alpha.datos.v1']).rows.length===3")
    c.eval("TEST.getHooks().addAction('afterFilter',x=>globalThis.filterCtx=x);TEST.renderFiltered()")
    assert c.eval("filterCtx.profile==='alpha' && filterCtx.rows===3 && filterCtx.pieces===6")
    c.eval("element('#undoLoad').onclick()")
    assert c.eval("TEST.getRows().length===0")
    # Only 404 falls back; a server error is surfaced without requesting general CSV.
    c.eval("requests=[];globalThis.fetch=async url=>{requests.push(url);return {status:500,ok:false}};TEST.loadExample()")
    flush(c)
    assert c.eval("requests.length===1 && element('#loadMsg').textContent.includes('HTTP 500')")
    assert c.eval("globalThis.errors===undefined && globalThis.infos===undefined")
    return c

def test_loaded_plugin_and_contexts():
    c = env()
    # Simulate the external script registering hooks before its load event.
    c.eval("TEST.getHooks();globalThis.got={}")
    c.eval(r"""
      globalThis.got={};
      TEST.getHooks().addFilter('filterInventoryRows',(rs,ctx)=>{
        got.filterInput=rs;got.filterContext=ctx;
        if(!Object.isFrozen(rs)||!Object.isFrozen(rs[0]))throw Error('input must be frozen');
        return [rs[0],rs[1]];
      });
      TEST.getHooks().addFilter('ignoreMixAlert',(initial,ctx)=>{
        got.mixContexts=(got.mixContexts||[]).concat([ctx]);
        return ctx.location==='MA01A1'&&ctx.kind==='almacen';
      });
      for(const name of ['afterLoad','afterPreview','afterImport','afterFilter'])
        TEST.getHooks().addAction(name,ctx=>got[name]=ctx);
      pluginNode._load();
    """)
    c.eval("TEST.boot({})")
    flush(c)
    assert c.eval("got.afterLoad.profile==='alpha' && got.afterLoad.rows===0 && got.afterLoad.locations===0")
    # Exercise a filter directly and verify identities/subset plus unchanged source array.
    c.eval("TEST.getRows().push({c:'a',u:'MA01A1',s:'S1',a:'Saldos',q:2},{c:'b',u:'MA01A1',s:'S2',a:'Merma',q:1},{c:'a',u:'MA02A1',s:'S3',a:'Saldos',q:3});TEST.index()")
    assert c.eval("TEST.getRows().length===3 && TEST.getVisible().length===2")
    assert c.eval("got.filterInput.length===3 && got.filterInput[0]!==TEST.getRows()[0] && Object.isFrozen(got.filterContext)")
    assert c.eval("(()=>{const original=[...TEST.getRows()];const out=TEST.getHooks().applyFilter('filterInventoryRows',got.filterInput,got.filterContext);return out.length===2&&out[0]===got.filterInput[0]&&out[1]===got.filterInput[1]&&TEST.getRows().every((r,i)=>r===original[i])})()")
    assert c.eval("TEST.getRows()[1].u==='MA01A1' && TEST.getRows()[1].a==='Merma'")
    assert c.eval("TEST.hasMix('MA01A1','almacen')===false && TEST.hasMix('MA01A1','cuenta')===true && TEST.hasMix('MA02A1','almacen')===false")
    assert c.eval("got.mixContexts.some(x=>x.location==='MA01A1'&&x.kind==='almacen'&&x.values.length===2&&Object.isFrozen(x.rows[0]))")
    # Invalid results preserve the current value and global aliases match the API.
    c.eval("TEST.getHooks().addFilter('ignoreMixAlert',()=> 'invalid');TEST.getHooks().addFilter('filterInventoryRows',()=>[{}])")
    assert c.eval("window.applyFilter('ignoreMixAlert',false,{location:'x'})===false")
    assert c.eval("(()=>{const input=got.filterInput;const out=window.applyFilter('filterInventoryRows',input,got.filterContext);return out.length===2&&out[0]===input[0]&&out[1]===input[1]})()")
    c.eval("TEST.getHooks().addAction('aliasTest',x=>globalThis.aliasValue=x.value);window.doAction('aliasTest',{value:42})")
    assert c.eval("aliasValue===42")
    # A throwing filter/action is isolated; later hooks and the visor still work.
    c.eval("TEST.getHooks().addFilter('throwingFilter',()=>{throw new Error('expected test exception')});TEST.getHooks().addAction('throwingAction',()=>{throw new Error('expected action exception')});const initial=TEST.getHooks().applyFilter('throwingFilter',17,{});TEST.getHooks().doAction('throwingAction',{});globalThis.hookStillWorks=TEST.getHooks().applyFilter('unknown',23,{})")
    assert c.eval("initial===17&&hookStillWorks===23&&globalThis.errors===2")
    # Preview uses profile plugin; imported storage remains the original source rows.
    c.eval("TEST.previewLoad([['Cuenta','Ubicación','SKU','Almacén','Cantidad'],['a','MA01A1','S1','Saldos','2'],['b','MA01A1','S2','Merma','1'],['a','MA02A1','S3','Saldos','3']],'prueba')")
    flush(c)
    assert c.eval("got.afterPreview.profile==='alpha' && got.afterPreview.label==='prueba' && got.afterPreview.summary.rows===2 && got.afterPreview.summary.accounts===2 && got.afterPreview.rejected===0")
    assert c.eval("Object.keys(got.afterPreview.summary).sort().join(',')==='accounts,locations,pieces,rows'")
    c.eval("element('#reportCutoff').value='';TEST.commitPendingLoad()")
    assert c.eval("got.afterImport.profile==='alpha' && got.afterImport.summary.rows===3 && got.afterImport.visible.rows===2 && got.afterImport.rejected===0")
    assert c.eval("TEST.getRows().length===3 && TEST.getVisible().length===2")
    # Ensure action contexts use documented exact keys, with immutable wrappers.
    assert c.eval("Object.keys(got.afterLoad).sort().join(',')==='locations,profile,rows'")
    assert c.eval("Object.keys(got.afterPreview).sort().join(',')==='label,profile,rejected,summary'")
    assert c.eval("Object.keys(got.afterImport).sort().join(',')==='label,profile,rejected,summary,visible'")
    c.eval("TEST.renderFiltered()")
    assert c.eval("got.afterFilter.profile==='alpha' && Object.keys(got.afterFilter).sort().join(',')==='filters,locations,pieces,profile,rows'")
    assert c.eval("Object.isFrozen(got.afterLoad)&&Object.isFrozen(got.afterPreview)&&Object.isFrozen(got.afterImport)&&Object.isFrozen(got.afterFilter)&&Object.isFrozen(got.afterFilter.filters)")

def test_location_modes():
    c = env()
    c.eval("""TEST.getHooks().addFilter('locationMatchModes',(modes,ctx)=>modes.concat([
      {value:'termina',label:'Termina con',description:'termina con ',match:(u,t)=>u.endsWith(t)},
      {value:'contiene',label:'Manipulada',description:'mala',match:()=>false},
      {value:'invalida',label:'',description:'',match:()=>true}
    ]));pluginNode._load();TEST.boot({});""")
    assert c.eval("TEST.getModes().map(m=>m.value).join(',')==='contiene,empieza,exacta,termina'")
    assert c.eval("element('#fModo').options.map(o=>o.textContent).join('|')==='Contiene|Empieza con|Exacta|Termina con'")
    c.eval("TEST.getRows().push({c:'a',u:'MA01A1',s:'S1',a:'X',q:1},{c:'a',u:'MA02A2',s:'S2',a:'X',q:2},{c:'a',u:'MA03A1',s:'S3',a:'X',q:3});TEST.index()")
    c.eval("TEST.setFilters({ubic:'A1',modo:'termina'});TEST.renderFiltered()")
    assert c.eval("TEST.filter().map(x=>x.u).join(',')==='MA01A1,MA03A1'")
    c.eval("TEST.setFilters({ubic:'A1,A2',modo:'termina',sku:'S2'});TEST.renderFiltered()")
    assert c.eval("TEST.filter().length===1&&TEST.filter()[0].u==='MA02A2'")
    c.eval("TEST.boot({F:{ubic:'A1',modo:'termina'}})")
    assert c.eval("TEST.getFilters().modo==='termina' && element('#fModo').value==='termina'")

def test_failed_plugin_and_base_profile():
    # Failed profile script load is silent and leaves hooks empty.
    c = env()
    c.eval("pluginNode._error();TEST.boot({});TEST.loadExample()")
    flush(c)
    assert c.eval("TEST.getHooks().applyFilter('unknown',false,{})===false && globalThis.errors===undefined && globalThis.infos===undefined")
    # Base mode must not create an external script element or request a plugin.
    b = env("")
    assert b.eval("typeof pluginNode==='undefined' && TEST.getLS().d==='visorinv.datos.v1'")
    b.eval("TEST.boot({})")
    assert b.eval("TEST.getHooks().applyFilter('unknown',false,{})===false")
    assert b.eval("TEST.getModes().map(x=>x.value).join(',')==='contiene,empieza,exacta'")
    # An unavailable saved extension falls back to the baseline mode.
    b.eval("TEST.setFilters({modo:'termina'});TEST.boot({F:{modo:'termina'}})")
    assert b.eval("TEST.getFilters().modo==='contiene'")
    # Another profile gets its own script name and storage namespace.
    alpha = env('?perfil=Alpha'); beta = env('?perfil=beta')
    assert alpha.eval("pluginNode.src.endsWith('/alpha.js')&&TEST.getLS().d==='visorinv.perfil.alpha.datos.v1'")
    assert beta.eval("pluginNode.src.endsWith('/beta.js')&&TEST.getLS().d==='visorinv.perfil.beta.datos.v1'")

if __name__ == '__main__':
    assert APP != re.findall(r"<script>(.*?)</script>", HTML, re.S)[0], "Could not instrument app startup"
    test_plugin_absent()
    test_loaded_plugin_and_contexts()
    test_location_modes()
    test_failed_plugin_and_base_profile()
    print('PASS: plugin ausente/presente/fallido; perfil base; filtros y acciones; inmutabilidad; carga y respaldo')
