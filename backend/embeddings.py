"""Local MiniLM inference. No network requests during indexing or retrieval."""
from functools import lru_cache
import numpy as np
from setup_model import CACHE, FILES, REV, valid

MODEL="all-MiniLM-L6-v2:"+REV[:12]+":uint8:160-32:v1"


class Encoder:
    def __init__(self):
        from tokenizers import Tokenizer
        import onnxruntime as ort
        if not all(valid(CACHE/name,digest) for name,(_,digest) in FILES.items()):
            raise FileNotFoundError("Run python setup_model.py")
        self.tokenizer=Tokenizer.from_file(str(CACHE/"tokenizer.json"))
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()
        opts=ort.SessionOptions()
        opts.intra_op_num_threads=2
        opts.inter_op_num_threads=1
        self.session=ort.InferenceSession(str(CACHE/"quant.onnx"),opts,providers=["CPUExecutionProvider"])

    def chunks(self,text):
        offsets=self.tokenizer.encode(text,add_special_tokens=False).offsets
        for i in range(0,len(offsets),128):
            end=min(i+160,len(offsets))
            yield text[offsets[i][0]:offsets[end-1][1]]
            if end==len(offsets):
                break

    def encode(self,texts):
        outputs=[]
        for start in range(0,len(texts),12):
            rows=[self.tokenizer.encode(t).ids for t in texts[start:start+12]]
            if max(map(len,rows))>256:
                raise ValueError("Text too long for embedding")
            ids=np.zeros((len(rows),max(map(len,rows))),dtype=np.int64)
            mask=np.zeros_like(ids)
            for i,row in enumerate(rows):
                ids[i,:len(row)]=row
                mask[i,:len(row)]=1
            feed={"input_ids":ids,"attention_mask":mask,"token_type_ids":np.zeros_like(ids)}
            hidden=self.session.run(None,{x.name:feed[x.name] for x in self.session.get_inputs()})[0]
            weights=mask[:,:,None].astype("float32")
            mean=(hidden*weights).sum(axis=1)/weights.sum(axis=1)
            outputs.append(mean/np.maximum(np.linalg.norm(mean,axis=1,keepdims=True),1e-12))
        return np.concatenate(outputs)


@lru_cache(maxsize=1)
def encoder():
    return Encoder()
