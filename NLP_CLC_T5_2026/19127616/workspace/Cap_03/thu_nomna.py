"""Run the public NomNaSite CRNN weights locally, without importing its web app.

Architecture/preprocessing: https://github.com/ds4v/NomNaSite/blob/main/crnn.py
Weights/vocabulary: that repository's assets/CRNN.h5 and assets/vocab.txt.
This trial never replaces accepted text or marks rows reviewed.
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
sys.path.insert(0,str(BASE/'.deps/nomtf'))
os.environ['TF_CPP_MIN_LOG_LEVEL']='2'
os.environ['TF_ENABLE_ONEDNN_OPTS']='0'
import numpy as np
import tensorflow as tf
from PIL import Image

class ConvBnRelu(tf.keras.layers.Layer):
    def __init__(self,filters,kernel_size,padding='same',**kwargs):
        super().__init__(**kwargs)
        self.conv=tf.keras.layers.Conv2D(filters,kernel_size,padding=padding,use_bias=True)
        self.bn=tf.keras.layers.BatchNormalization()
        self.relu=tf.keras.layers.ReLU()
    def call(self,x,training=False):
        return self.relu(self.bn(self.conv(x),training=training))

def model():
    inp=tf.keras.layers.Input((432,48,3),name='image')
    x=inp
    blocks=[('block1_convbn',64,3,True),('block2_convbn',128,3,True),
            ('block3_convbn1',256,3,False),('block3_convbn2',256,3,True),
            ('block4_convbn1',512,3,False),('block4_convbn2',512,3,True),
            ('block5_convbn1',512,2,False),('block5_convbn2',512,2,False)]
    for name,filters,kernel,pool in blocks:
        x=ConvBnRelu(filters,kernel,padding='valid' if kernel==2 else 'same',name=name)(x)
        if pool:x=tf.keras.layers.MaxPool2D((2,2))(x)
    x=tf.keras.layers.Reshape((x.shape[1],x.shape[2]*x.shape[3]),name='rnn_input')(x)
    for name in ['bigru1','bigru2']:
        x=tf.keras.layers.Bidirectional(tf.keras.layers.GRU(256,return_sequences=True),name=name)(x)
    vocab=(BASE/'.deps/nomnasite/vocab.txt').read_text(encoding='utf-8').splitlines()
    lookup=tf.keras.layers.StringLookup(vocabulary=vocab,mask_token='[PAD]',invert=True)
    x=tf.keras.layers.Dense(lookup.vocabulary_size()+1,activation='softmax',name='rnn_output')(x)
    network=tf.keras.Model(inp,x)
    network.load_weights(BASE/'.deps/nomnasite/CRNN.h5')
    assert network.output_shape[-1]==7482
    return network,lookup

def preprocess(image):
    image=tf.convert_to_tensor(np.asarray(image.convert('RGB')),dtype=tf.float32)
    image=tf.image.resize(image,(432,48),preserve_aspect_ratio=True)
    dh=432-tf.shape(image)[0];dw=48-tf.shape(image)[1]
    left=(dw+1)//2;right=dw-left
    return tf.pad(image,[[0,dh],[left,right],[0,0]],constant_values=255)/255

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pages',type=int,default=3)
    args=parser.parse_args()
    tf.config.threading.set_intra_op_parallelism_threads(6)
    tf.config.threading.set_inter_op_parallelism_threads(1)
    network,lookup=model()
    out=HERE/'06_Cai_tien/ocr_nomna';out.mkdir(parents=True,exist_ok=True)
    for page in range(326,max(168,326-args.pages),-1):
        target=out/f'{page-1:03}.json'
        if target.exists():
            print(f'{page}: cached',flush=True);continue
        # Match the independent Paddle trial crop coordinates on the pilot.
        pilot=HERE/f'06_Cai_tien/ocr_paddle/{page-1:03}.json'
        if pilot.exists():
            data=json.loads(pilot.read_text(encoding='utf-8'));boxes=data['boxes']
        else:
            data=json.loads((HERE/f'01_OCR/ocr_tho/NOM/{page-1:03}.json').read_text(encoding='utf-8'))
            from ocr_nom_align.tokens import is_nom_char
            with Image.open(HERE/f'01_OCR/imgFromPdf/{page-1:03}.png') as source:
                w,h=source.size
            boxes=[]
            for box in data['boxes']:
                t=box['transcription'];(x0,y0),_,(x1,y1),_=box['points']
                count=sum(is_nom_char(c) for c in t)
                if count>=4 and count/max(1,sum(c.isalnum() for c in t))>=.6 and .21*w<(x0+x1)/2<.76*w and x1-x0>=.025*w:
                    boxes.append(box)
        with Image.open(HERE/f'01_OCR/imgFromPdf/{page-1:03}.png') as source:
            crops=[]
            for box in boxes:
                (x0,y0),_,(x1,y1),_=box['points']
                crops.append(preprocess(source.crop((max(0,x0-3),max(0,y0-3),min(source.width,x1+3),min(source.height,y1+3)))))
        if not crops:raise ValueError(f'No columns on page {page}')
        probs=network(tf.stack(crops),training=False).numpy()
        decoded=tf.keras.backend.ctc_decode(probs,np.full(len(crops),probs.shape[1]),greedy=True)[0][0].numpy()
        recognized=[]
        for indices,box in zip(decoded,boxes,strict=True):
            indices=indices[:24]
            indices=indices[(indices>1)]
            text=tf.strings.reduce_join(lookup(indices)).numpy().decode('utf-8')
            recognized.append({'transcription':text,'points':box['points'],'difficult':False,
                               'confidence':None,'previous_ocr_text':box['transcription']})
        target.write_text(json.dumps({'pdf_page':page,'engine':'NomNaSite_CRNN',
          'status':'THU_NGHIEM_CHUA_RA_ANH','source':'https://github.com/ds4v/NomNaSite',
          'weights_sha256':hashlib.sha256((BASE/'.deps/nomnasite/CRNN.h5').read_bytes()).hexdigest(),
          'limitation':'Dò cột phụ thuộc Tesseract; OCR thử chưa có CER trên bản chép chuẩn. Không tự thay nguồn.',
          'boxes':recognized},ensure_ascii=False,indent=2),encoding='utf-8')
        print(f'{page}: {len(recognized)} NomNa columns',flush=True)
if __name__=='__main__':main()
