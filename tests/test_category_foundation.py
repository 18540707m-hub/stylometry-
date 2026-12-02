import unittest
from category_engine import FreeCategory, Generator, Cell, CellStore, FiniteMap, compare
from stylometry_adapter.__main__ import build

class FoundationTests(unittest.TestCase):
    def test_free_category(self):
        c=FreeCategory()
        for x in 'ABCD': c.add_object(x)
        f,g,h=[c.add_generator(Generator(i,a,b)) for i,a,b in [('f','A','B'),('g','B','C'),('h','C','D')]]
        self.assertEqual(c.compose(f,c.identity('A')),f)
        self.assertEqual(c.compose(c.identity('B'),f),f)
        self.assertEqual(c.compose(h,c.compose(g,f)),c.compose(c.compose(h,g),f))
        with self.assertRaises(ValueError): c.compose(f,g)
    def test_globular(self):
        s=CellStore(); s.add(Cell('A',0)); s.add(Cell('B',0))
        for x in ['f','g']: s.add(Cell(x,1,'A','B'))
        for x in ['a','b']: s.add(Cell(x,2,'f','g'))
        s.add(Cell('c',3,'a','b'))
        s.add(Cell('h',1,'B','A'))
        with self.assertRaises(ValueError): s.add(Cell('bad',2,'f','h'))
    def test_finite(self):
        f=FiniteMap(frozenset([1]),frozenset([2]),frozenset([(1,2)]))
        self.assertEqual(f.compose(FiniteMap.identity([1])),f)
        self.assertEqual(compare(f,f)['rmse'],0)
        with self.assertRaises(ValueError): FiniteMap(frozenset([1]),frozenset([2]),frozenset())
    def test_adapter(self):
        reg={m:{'family':'lexical'} for m in ['M002','M003','M004','M047','M055']}
        obs=[{'metric_id':m,'scale':'paragraph','entity_id':1,'value':v} for m,v in [('M002',4),('M003',3),('M004',.75)]]
        r=build({'registry':{'selected_metrics':reg},'run':{'metric_observations':obs,'relational_observations':[{'metric_id':'M047','scale':'sentence','value':{'jaccard':.5}}]}})
        self.assertEqual(len(r['generators']),2); self.assertEqual(r['unobserved_metrics'],['M055']); self.assertEqual(len(r['evidence']),4)
        self.assertTrue(r['diagnostics'][-1]['exact'])
if __name__=='__main__': unittest.main()
