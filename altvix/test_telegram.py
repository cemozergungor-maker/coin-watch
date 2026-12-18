from unittest.mock import Mock
from alerts import telegram,text_for
import unittest
class Telegram(unittest.TestCase):
    def test_response(self):
        for code,data,state,delay in [(200,dict(ok=True,result={'message_id':5}),'sent',0),(200,{},'unconfirmed',0),(429,dict(parameters={'retry_after':45}),'retry',45),(403,{},'rejected',0),(502,{},'unconfirmed',0)]:
            response=Mock(status_code=code)
            response.json.return_value=data
            post=Mock(return_value=response)
            self.assertEqual(telegram('fake','fake','test',post),(state,delay))
            post.assert_called_once()
    def test_timeout(self):
        self.assertEqual(telegram('fake','fake','test',Mock(side_effect=TimeoutError())),('unconfirmed',0))
    def test_message(self):
        m=text_for(dict(t=1797606000000,symbol='SOL',direction='LONG',entry='100',tp='104',sl='98'))
        for x in ['SOLUSDT.P','LONG','ENTRY 100','TP 104','SL 98','interval=60']:self.assertIn(x,m)
