import json, unittest
from gate import HERE, CHECKS, queue, baseline, packs

class GateTest(unittest.TestCase):
    def setUp(self):
        self.rows = baseline()
        self.new = dict(题目='机场跑道',大类='交通',子类='出行设施',难度='普通',来源='原词跑道',状态='待审')
        self.ok = dict(self.new,状态='通过',审核人='测试',审核说明='可画飞机和机场标线',
                       检查={k:'通过' for k in CHECKS})

    def run_queue(self,item,prev):
        return queue([item],self.rows.copy(),prev)

    def test_review(self):
        for s in ['存疑','驳回']:
            item = dict(self.ok,状态=s)
            self.assertEqual(self.rows,self.run_queue(item,[self.new]))
        self.assertEqual(self.rows,self.run_queue(self.new,[]))
        self.assertEqual(self.rows,self.run_queue(self.ok,[self.new]))
        self.assertEqual(len(self.rows)+1,len(self.run_queue(self.ok,[self.ok])))

    def test_bypasses(self):
        for item,prev in [(self.ok,[]),(dict(self.ok,检查={}),[self.new]),
            (dict(self.ok,检查=dict(self.ok['检查'],难度='存疑')),[self.new]),
            (dict(self.ok,审核人=''),[self.new]),(dict(self.ok,题目='篡改'),[self.new]),
            (dict(self.new,题目='西红柿'),[]),(dict(self.new,题目='篮球'),[]),
            (dict(self.new,题目='交通'),[]),(dict(self.new,题目='跑道',子类='机场跑道'),[]),
            (self.new,[self.ok]),(dict(self.new,状态='已上线'),[])]:
            with self.subTest(item=item),self.assertRaises(ValueError):
                self.run_queue(item,prev)
        with self.assertRaises(ValueError):
            queue([],self.rows,[self.new])

    def test_base(self):
        self.assertEqual(8267,len(self.rows))
        self.assertEqual(26,len(packs(self.rows)))

if __name__=='__main__':
    unittest.main()
