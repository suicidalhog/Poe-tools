"""Small weighted LRU. Weight counts retained branch entries, not bytes."""
from collections import OrderedDict
class BranchCache:
    def __init__(self,max_entries=128,max_weight=2048):
        self.max_entries=max_entries;self.max_weight=max_weight;self.weight=0;self.data=OrderedDict()
    def get(self,key):
        if key not in self.data:return None
        self.data.move_to_end(key);return self.data[key]
    def put(self,key,value):
        if key in self.data:self.weight-=len(self.data.pop(key))
        if len(value)>self.max_weight:return
        while self.data and (len(self.data)>=self.max_entries or self.weight+len(value)>self.max_weight):
            _,old=self.data.popitem(last=False);self.weight-=len(old)
        self.data[key]=value;self.weight+=len(value)
    def clear(self):self.data.clear();self.weight=0
