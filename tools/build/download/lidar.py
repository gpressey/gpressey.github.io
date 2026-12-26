import json,urllib.request,rasterio
from rasterio.warp import transform_bounds
B=(-79.4475,43.6938,-79.4270,43.7105)
req=urllib.request.Request('https://datacube.services.geo.ca/stac/api/search',data=json.dumps({"bbox":B,"collections":["hrdem-lidar","hrdem-mosaic-1m"],"limit":20}).encode(),headers={'Content-Type':'application/json','User-Agent':'map-builder/1.0'})
r=json.load(urllib.request.urlopen(req,timeout=60))
for f in r['features']:
    print(f['id'],f['collection'],f['properties'].get('datetime'),[(k,a['href']) for k,a in f['assets'].items() if k in('dtm','dsm')])
f=[f for f in r['features'] if 'dtm' in f['assets'] and 'dsm' in f['assets']]
f.sort(key=lambda f:f['collection']!='hrdem-mosaic-1m')
for g in f:
  try:
    for k in('dtm','dsm'):
        with rasterio.open('/vsicurl/'+g['assets'][k]['href']) as s:
            w=rasterio.windows.from_bounds(*transform_bounds(4326,s.crs,*B),transform=s.transform).round_offsets().round_lengths()
            a=s.read(1,window=w);pr=s.profile;pr.update(driver='GTiff',width=a.shape[1],height=a.shape[0],transform=s.window_transform(w),tiled=False,compress='deflate');pr.pop('blockxsize',0);pr.pop('blockysize',0)
            v=a[a>-1000];print(g['id'],k,a.shape,s.crs.to_epsg(),s.res,v.size/a.size,v.min(),v.max())
            if v.size/a.size<.95: raise Exception('sparse')
            rasterio.open(k+'.tif','w',**pr).write(a,1)
    break
  except Exception as e: print('ERR',e)
