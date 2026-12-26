import pymupdf,glob
for f in glob.glob('city/*.pdf'):
    p=pymupdf.open(f)[0];print(f,p.rect,p.rotation); k=min(3,9000/max(p.rect.width,p.rect.height)); p.get_pixmap(matrix=pymupdf.Matrix(k,k)).save('city/'+f.split('Design-')[1][:-4]+'.png')
