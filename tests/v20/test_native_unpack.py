import unittest
from unittest.mock import patch
import numpy as np
from monitor.v20.receiver import native_unpack as unpack


def pack(values,bits):
    group=4 if bits in (10,14) else 2 if bits==12 else 1
    return b''.join(sum(int(v)<<(bits*j) for j,v in enumerate(values[i:i+group])).to_bytes(group*bits//8,'little') for i in range(0,len(values),group))


class NativeUnpackTests(unittest.TestCase):
    def test_join_single_block_reuses_storage_and_multiple_preserves_order(self):
        a=unpack.NativeRecords(np.arange(12,dtype=np.uint32).reshape(3,4))
        b=unpack.NativeRecords(np.arange(12,20,dtype=np.uint32).reshape(2,4))
        self.assertIs(unpack.join_records([a]),a)
        self.assertEqual(unpack.join_records([]),[])
        np.testing.assert_array_equal(unpack.join_records([a,b]).array,
                                      np.concatenate([a.array,b.array]))

    def test_all_adc_values_random_splits_and_wrap(self):
        rng=np.random.default_rng(234)
        for bits in (8,10,12,14,16):
            for channels in (1,2):
                values=np.r_[np.arange(1<<bits,dtype=np.uint32),rng.integers(0,1<<bits,1024,dtype=np.uint32)]
                count=len(values)//channels;payload=pack(values,bits)
                stamp,index,period=0xfffffff0,0xfffffff8,0xfffffff1
                expected=[((stamp+i*period)&0xffffffff,int(values[i*channels]),int(values[i*channels+1]) if channels==2 else 0,(index+i)&0xffffffff) for i in range(count)]
                with self.subTest(bits=bits,channels=channels):
                    self.assertEqual(unpack.unpack_native(payload,bits,channels,count,stamp,period,index),expected)
                    self.assertEqual(list(unpack.unpack_native(payload,bits,channels,count,stamp,period,index,True)),expected)
                    split=64; byte=split*channels*bits//8
                    first=unpack.unpack_native(payload[:byte],bits,channels,split,stamp,period,index)
                    second=unpack.unpack_native(payload[byte:],bits,channels,count-split,(stamp+split*period)&0xffffffff,period,(index+split)&0xffffffff)
                    self.assertEqual(first+second,expected)
    def test_optional_numpy_and_bounded_readonly_cache(self):
        with patch.object(unpack,'np',None):
            self.assertIsNone(unpack.unpack_native(b'',8,1,0,0,1,0))
        for n in range(40):unpack._offsets(n)
        self.assertLessEqual(unpack._offsets.cache_info().currsize,32)
        self.assertFalse(unpack._offsets(10).flags.writeable)

if __name__=='__main__':unittest.main()
