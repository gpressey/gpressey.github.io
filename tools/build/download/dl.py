import json,urllib.request,urllib.parse,concurrent.futures as cf
R='https://gis.toronto.ca/arcgis/rest/services'
B='-79.4475,43.6938,-79.4270,43.7105'
L={'building':('cot_geospatial3',2),'road':('cot_geospatial3',3),'sidewalk':('cot_geospatial3',6),'contour':('cot_geospatial3',8),'treed':('cot_geospatial3',9),'tree':('cot_geospatial3',10),'pole':('cot_geospatial3',11),'parking':('cot_geospatial3',13),'cutcurb':('cot_geospatial3',18),'uftree':('cot_geospatial13',79),'park':('cot_geospatial27',3),'signal':('cot_geospatial2',9),'stop':('cot_geospatial7',1),'subway':('cot_geospatial7',11),'busroute':('cot_geospatial7',10),'shelter':('cot_geospatial2',35),'bench':('cot_geospatial2',26),'bikepark':('cot_geospatial2',27),'centreline':('cot_geospatial',2),'trail':('cot_geospatial',16),'crossing':('cot_geospatial2',57),'bridge':('cot_geospatial24',3),'zoneheight':('cot_geospatial11',9)}
def q(s,i,off,n=1000):
    p=dict(where='1=1',geometry=B,geometryType='esriGeometryEnvelope',inSR=4326,outSR=4326,spatialRel='esriSpatialRelIntersects',outFields='*',f='geojson',resultOffset=off,resultRecordCount=n)
    for t in range(3):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(f'{R}/{s}/FeatureServer/{i}/query?'+urllib.parse.urlencode(p),headers={'User-Agent':'map-builder/1.0'}),timeout=90))
        except Exception as e: err=e
    raise err
def go(k):
    s,i=L[k]; out=[];off=0
    while True:
        r=q(s,i,off); f=r.get('features',[]); out+=f
        if not f or len(f)<1000 and not (r.get('properties')or{}).get('exceededTransferLimit') and not r.get('exceededTransferLimit'): break
        off+=len(f)
    json.dump({'type':'FeatureCollection','features':out},open(f'gis/{k}.json','w'))
    return k,len(out),out[0]['geometry']['type'] if out else '',{a:b for a,b in out[0]['properties'].items() if b not in(None,'',' ')} if out else ''
with cf.ThreadPoolExecutor(8) as p:
    for f in cf.as_completed([p.submit(go,k) for k in L]):
        try: print(*f.result())
        except Exception as e: print('ERR',e)
