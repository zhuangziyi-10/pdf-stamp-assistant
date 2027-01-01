"""Offline document rectification and OCR. The bundled runtime never downloads models."""
import io,math
from functools import lru_cache
import cv2 as cv
import numpy as np
from PIL import Image,ImageOps
from layoutread import Layout,Table

@lru_cache(maxsize=1)
def model():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR(intra_op_num_threads=3,inter_op_num_threads=1,text_score=0.28,limit_side_len=1600)

def rectify(img):
    img=ImageOps.exif_transpose(img).convert('RGB')
    img.thumbnail((3000,3000),Image.Resampling.LANCZOS)
    raw=cv.cvtColor(np.array(img),cv.COLOR_RGB2BGR)
    gray=cv.cvtColor(raw,cv.COLOR_BGR2GRAY)
    h,w=gray.shape
    edge=cv.Canny(cv.GaussianBlur(gray,(5,5),0),38,124)
    for cnt in sorted(cv.findContours(edge,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0],key=cv.contourArea,reverse=True)[:3]:
        if not .65*h*w<cv.contourArea(cnt)<.97*h*w:continue
        poly=cv.approxPolyDP(cnt,.018*cv.arcLength(cnt,True),True).reshape(-1,2)
        if len(poly)!=4 or not cv.isContourConvex(poly):continue
        p=poly.astype(np.float32)
        s=p.sum(1);d=p[:,1]-p[:,0];idx=[s.argmin(),d.argmin(),s.argmax(),d.argmax()]
        if len(set(idx))<4:continue
        if not any((x<.02*w or x>.98*w or y<.02*h or y>.98*h) for x,y in p):continue
        if np.median(gray[:max(2,h//40)])>200:continue
        matrix=cv.getPerspectiveTransform(p[idx],np.float32([[0,0],[w-1,0],[w-1,h-1],[0,h-1]]))
        raw=cv.warpPerspective(raw,matrix,(w,h),borderValue=(255,255,255));break
    gray=cv.cvtColor(raw,cv.COLOR_BGR2GRAY)
    lines=cv.HoughLinesP(cv.Canny(gray,60,170),1,np.pi/720,70,minLineLength=max(45,w//9),maxLineGap=15)
    if lines is not None:
        angles=[(math.degrees(math.atan2(b-y,a-x))+45)%90-45 for x,y,a,b in lines.reshape(-1,4)]
        angles=[a for a in angles if abs(a)<16]
        if len(angles)>1 and abs(np.median(angles))>.18:
            m=cv.getRotationMatrix2D((w/2,h/2),float(np.median(angles)),1)
            nw=int(abs(m[0,0])*w+abs(m[0,1])*h);nh=int(abs(m[1,0])*w+abs(m[1,1])*h)
            m[:,2]+=[(nw-w)/2,(nh-h)/2]
            raw=cv.warpAffine(raw,m,(nw,nh),borderValue=(255,255,255))
    return raw

def centers(line,minimum):
    indices=np.where(line>=minimum)[0]
    return [int(np.mean(v)) for v in np.split(indices,np.where(np.diff(indices)>3)[0]+1) if len(v)]
def recognize(raw):
    gray=cv.cvtColor(raw,cv.COLOR_BGR2GRAY);h,w=gray.shape
    small=cv.resize(gray,(max(8,w//8),max(8,h//8)))
    back=cv.resize(cv.GaussianBlur(cv.dilate(small,np.ones((7,7),'uint8')),(11,11),0),(w,h))
    gray=cv.divide(gray,np.maximum(back,70),scale=255)
    mask=cv.adaptiveThreshold(gray,255,cv.ADAPTIVE_THRESH_GAUSSIAN_C,cv.THRESH_BINARY_INV,31,12)
    hor=cv.morphologyEx(mask,cv.MORPH_OPEN,np.ones((1,max(38,w//24)),'uint8'))
    ver=cv.morphologyEx(mask,cv.MORPH_OPEN,np.ones((max(38,h//24),1),'uint8'))
    grid=hor|ver
    boxes=[]
    for cnt in cv.findContours(cv.dilate(grid,np.ones((3,3),'uint8')),cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0]:
        x,y,bw,bh=cv.boundingRect(cnt)
        if bw<w*.17 or bh<40:continue
        xs=centers((ver[y:y+bh,x:x+bw]>0).sum(0),bh*.42)
        ys=centers((hor[y:y+bh,x:x+bw]>0).sum(1),bw*.42)
        if len(xs)>=3 and len(ys)>=3:boxes.append(([a+x for a in xs],[a+y for a in ys]))
    # Thick strokes in large product codes resemble rules. Preserve the colour
    # image unless a grid was actually located, and erase only inside tables.
    if not boxes:
        words,_=model()(raw,use_cls=False)
        if words and np.mean([item[2] for item in words])>=.84:
            return words,boxes
    rules=cv.dilate(grid,np.ones((2,2),'uint8'))
    for xs,ys in boxes:
        area=np.s_[max(0,ys[0]-3):ys[-1]+4,max(0,xs[0]-3):xs[-1]+4]
        gray[area][rules[area]>0]=255
    words,_=model()(gray,use_cls=False)
    return words or [],boxes

def readscan(img,page=1):
    raw=rectify(img);candidates=[]
    for angle in (0,90,180,270):
        a=np.ascontiguousarray(np.rot90(raw,angle//90))
        words,grids=recognize(a)
        score=sum(min(30,len(s))*float(conf)**3 for _,s,conf in words)
        candidates.append((score,angle,words,grids))
        if angle==0 and len(words)>=3 and np.mean([w[2] for w in words])>.94:break
    _,angle,words,grids=max(candidates,key=lambda x:x[0])
    if not words:raise ValueError(f'第 {page} 页没有识别到文字，请核对原图')
    raw=np.ascontiguousarray(np.rot90(raw,angle//90))
    h,w=raw.shape[:2];sc=min(595/w,842/h) if h>w else min(842/w,595/h)
    scale=lambda box:tuple(a*sc for a in box)
    result=Layout(page,w*sc,h*sc,[],[f'第 {page} 页为 OCR 结果，请核对编号、金额和日期'])
    tables=[]
    for xs,ys in grids:
        cells=[[scale((x,y,X,Y)) for x,X in zip(xs,xs[1:])] for y,Y in zip(ys,ys[1:])]
        tables.append(Table(scale((xs[0],ys[0],xs[-1],ys[-1])),[['']*(len(xs)-1) for _ in cells],cells))
    for poly,txt,conf in words:
        if conf<.84:result.warnings.append(f'第 {page} 页低置信度：{txt[:55]}')
        arr=np.array(poly);x,y=arr.mean(0)
        for (xs,ys),tab in zip(grids,tables):
            if xs[0]<=x<xs[-1] and ys[0]<=y<ys[-1]:
                r=np.searchsorted(ys,y,side='right')-1;c=np.searchsorted(xs,x,side='right')-1
                tab.rows[r][c]=(tab.rows[r][c]+'\n'+txt).strip()
                break
        else:
            b=scale((*arr.min(0),*arr.max(0)))
            result.blocks.append(dict(text=txt,bbox=b,size=max(8,min(28,(b[3]-b[1])*.85))))
    for (xs,ys),tab in zip(grids,tables):
        for r in range(1,len(tab.rows)):
            for c,title in enumerate(tab.rows[0]):
                if not any(v in title for v in ('图片','照片','图样','产品图','商品图')):continue
                crop=raw[ys[r]+3:ys[r+1]-3,xs[c]+3:xs[c+1]-3]
                if crop.size and np.mean(crop<200)>.025:
                    tab.images[r,c]=[dict(image=cv.imencode('.png',crop)[1].tobytes(),bbox=tab.cells[r][c])]
                    result.warnings.append(f'第 {page} 页表格第 {r+1} 行图片来自扫描裁切，请复核')
        result.blocks.append(dict(table=tab,bbox=tab.box))
    result.blocks.sort(key=lambda b:(b['bbox'][1],b['bbox'][0]))
    return result
