#!/usr/bin/env python3
"""Synthetic v1-style local demo. It is not the game protocol."""
import argparse,json,socket,socketserver,struct
MAX=1024*1024
DEMO={'schema':1,'source':'synthetic_demo','account':'demo_local','characters':[{'name':'DemoKnight','level':80,'job':'Knight','experience':123456,'gold':5000,'attributes':{'strength':100,'spirit':40,'talent':60,'agility':50,'health':80},'inventory':[{'name':'Demo Sword','count':1}],'skills':[],'quests':[]}],'warehouse':[]}
def read_exact(s,n):
    out=bytearray()
    while len(out)<n:
        b=s.recv(n-len(out))
        if not b:raise ValueError('truncated frame')
        out+=b
    return bytes(out)
def receive(s):
    n,=struct.unpack('!I',read_exact(s,4))
    if not 0<n<=MAX:raise ValueError('bad frame length')
    return json.loads(read_exact(s,n))
def send(s,obj):
    b=json.dumps(obj).encode();s.sendall(struct.pack('!I',len(b))+b)
class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(5)
        try:
            if receive(self.request)=={'operation':'read_demo_account'}:send(self.request,DEMO)
        except (OSError,ValueError):pass
class Server(socketserver.TCPServer):allow_reuse_address=True
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=('serve','fetch'));p.add_argument('--port',type=int,default=18765);a=p.parse_args()
    if a.mode=='serve':
        with Server(('127.0.0.1',a.port),Handler) as s:
            print('Synthetic loopback server',flush=True)
            try:s.serve_forever()
            except KeyboardInterrupt:pass
    else:
        with socket.create_connection(('127.0.0.1',a.port),timeout=5) as s:send(s,{'operation':'read_demo_account'});print(json.dumps(receive(s),indent=2))
