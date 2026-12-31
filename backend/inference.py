from functools import lru_cache
from pathlib import Path
import numpy as np
from setup_nli import ROOT,FILES,REV,valid

@lru_cache(maxsize=1)
def engine():
    from tokenizers import Tokenizer
    import onnxruntime as ort
    if not all(valid(ROOT/Path(k).name,v) for k,v in FILES.items()):
        raise FileNotFoundError("Run python setup_nli.py")
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=2
    opts.inter_op_num_threads=1
    t=Tokenizer.from_file(str(ROOT/"tokenizer.json"))
    t.enable_truncation(max_length=256)
    return t,ort.InferenceSession(str(ROOT/"model_quint8_avx2.onnx"),opts,providers=["CPUExecutionProvider"])


def classify(premise,hypothesis):
    tokenizer,session=engine()
    pair=tokenizer.encode(premise,hypothesis)
    batch={"input_ids":[pair.ids],"attention_mask":[pair.attention_mask],"token_type_ids":[pair.type_ids]}
    result=session.run(None,{x.name:np.asarray(batch[x.name],dtype=np.int64) for x in session.get_inputs()})[0][0]
    values=np.exp(result-result.max())
    scores=dict(zip(("contradiction","entailment","neutral"),(values/values.sum()).tolist()))
    return dict(label=max(scores,key=scores.get),scores=scores,revision=REV)
