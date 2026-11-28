#!/usr/bin/env python3
"""Offline Priston records. No network, authentication, or live-process access."""
import argparse, hashlib, ipaddress, json, struct, sys
from pathlib import Path
from collections import defaultdict, Counter

MAX_RECORD = 4*1024*1024

def packets(path):
    endian=None; interfaces=[]
    with Path(path).open('rb') as f:
        while True:
            h=f.read(8)
            if not h: return
            if len(h)!=8: raise ValueError('short PCAPNG block')
            if h[:4]==b'\x0a\x0d\x0d\x0a':
                bom=f.read(4); endian={b'\x4d\x3c\x2b\x1a':'<',b'\x1a\x2b\x3c\x4d':'>'}.get(bom)
                if not endian: raise ValueError('invalid byte order')
                n=struct.unpack(endian+'I',h[4:])[0]
                if not 28<=n<=64*1024*1024: raise ValueError('bad section size')
                body=bom+f.read(n-12); interfaces=[]
            else:
                if endian is None: raise ValueError('missing section')
                t,n=struct.unpack(endian+'II',h)
                if n<12 or n>64*1024*1024 or n%4: raise ValueError('bad block size')
                body=f.read(n-8)
            if len(body)!=n-8 or struct.unpack_from(endian+'I',body,len(body)-4)[0]!=n: raise ValueError('bad block trailer')
            t=struct.unpack_from(endian+'I',h)[0]
            if t==1: interfaces.append(struct.unpack_from(endian+'H',body)[0])
            elif t==6:
                iid,_,_,cap,wire=struct.unpack_from(endian+'IIIII',body)
                if iid>=len(interfaces) or 20+cap>len(body)-4: raise ValueError('invalid packet')
                if interfaces[iid]!=1: raise ValueError('only Ethernet supported')
                yield body[20:20+cap],cap<wire
            elif t in (2,3): raise ValueError('unsupported packet block')

def incoming(path,client,port=10012):
    addr=ipaddress.IPv4Address(client).packed; flows=defaultdict(list)
    for p,cut in packets(path):
        if len(p)<14: continue
        kind=int.from_bytes(p[12:14],'big'); off=14
        while kind in (0x8100,0x88a8,0x9100) and len(p)>=off+4:
            kind=int.from_bytes(p[off+2:off+4],'big'); off+=4
        if kind!=0x800 or len(p)<off+20: continue
        ip=p[off:]; ihl=(ip[0]&15)*4
        if ip[0]>>4!=4 or ihl<20 or ip[9]!=6 or ip[16:20]!=addr: continue
        if int.from_bytes(ip[6:8],'big')&0x3fff: raise ValueError('fragmented IPv4 unsupported')
        total=int.from_bytes(ip[2:4],'big'); tcp=ip[ihl:total]
        if len(tcp)<20: continue
        sp,dp,seq=struct.unpack_from('!HHI',tcp)
        if sp!=port: continue
        thl=(tcp[12]>>4)*4
        if cut or len(ip)<total or thl<20 or len(tcp)<thl: raise ValueError('truncated selected TCP')
        flags=tcp[13]; data=tcp[thl:]
        if flags&2 or data: flows[(str(ipaddress.IPv4Address(ip[12:16])),sp,dp)].append((seq,bool(flags&2),data))
    return flows

def reassemble(segs):
    syns={q for q,s,_ in segs if s}
    if len(syns)>1: raise ValueError('reused tuple')
    base=(next(iter(syns))+1)&0xffffffff if syns else segs[0][0]
    blocks=[]
    for q,s,d in segs:
        if d:
            x=(q+int(s)-base)&0xffffffff
            if x>=2**31:x-=2**32
            blocks.append((x,d))
    if not blocks:return b'',0
    blocks.sort(); origin=blocks[0][0]
    if syns and origin: raise ValueError('missing initial bytes')
    out=bytearray(); duplicate=0
    for x,d in blocks:
        x-=origin
        if x>len(out):raise ValueError('TCP gap')
        n=min(len(d),len(out)-x)
        if out[x:x+n]!=d[:n]:raise ValueError('conflicting retransmission')
        duplicate+=n;out.extend(d[n:])
    return bytes(out),duplicate

def fixed(b):return b.split(b'\0',1)[0].decode('cp1252',errors='replace')
def i32(b,p):return struct.unpack_from('<i',b,p)[0]
def u32(b,p):return struct.unpack_from('<I',b,p)[0]
def roster(b):
    if len(b)!=400 or fixed(b[:16])!='PS_TAILID 1.10':raise ValueError('incompatible roster')
    return {'account':fixed(b[16:48]),'characters':[{'slot':i,'name':n} for i in range(11) if (n:=fixed(b[48+i*32:80+i*32]))]}
def decompress(b,limit=8192):
    out=bytearray();j=0
    while j<len(b):
        f=b[j];j+=1;n=f&127
        if not n or len(out)+n>limit:raise ValueError('invalid run')
        if f&128:out.extend(bytes(n))
        else:
            if j+n>len(b):raise ValueError('truncated literal')
            out.extend(b[j:j+n]);j+=n
    return bytes(out)

def inventory(b,offset,limit,decoded_size):
    from item_layout import decode_candidates
    throw,count,sub,nbytes=struct.unpack_from('<iiii',b,offset);p=offset+16;end=p+nbytes
    if not (0<=throw<=64 and 0<=sub<=count<=200 and 0<=nbytes and end<=limit<=len(b)):raise ValueError('bad inventory metadata')
    items=[]
    for i in range(count):
        if p+4>end:raise ValueError('missing block')
        n=u32(b,p)
        if n<5 or p+n>end:raise ValueError('bad block length')
        r=decompress(b[p+4:p+n])
        if len(r)!=decoded_size:raise ValueError('unexpected decoded size')
        slot,x,y,position=struct.unpack_from('<iiii',r)
        item={'record_index':i,'slot_index':slot,'x':x,'y':y,'position_code':position,'group':'primary' if i<sub else 'secondary','compressed_bytes':n,'decoded_bytes':len(r)}
        if decoded_size==548:
            item.update(item_code_candidate=f'0x{u32(r,40):08X}',name_candidate=fixed(r[44:76]),weight_candidate=i32(r,76),price_candidate=i32(r,80),potion_count_candidate=i32(r,88))
        item['stats_candidate']=decode_candidates(r)
        items.append(item);p+=n
    if p!=end:raise ValueError('inventory length mismatch')
    return {'record_count':count,'primary_records':sub,'secondary_records':count-sub,'compressed_bytes':nbytes,'end_offset_exclusive':end,'items':items}

def basic(b):
    job,level,*attrs=struct.unpack_from('<Ii5i',b,196)
    if not 1<=level<=1000:raise ValueError('implausible level')
    return {'name':fixed(b[16:48]),'job_code':job,'level':level,'attributes':dict(zip(('strength','spirit','talent','agility','health'),attrs)),'gold':i32(b,340),'experimental':{'statpoints':i32(b,352),'life':list(struct.unpack_from('<2h',b,308)),'mana':list(struct.unpack_from('<2h',b,312)),'stamina':list(struct.unpack_from('<2h',b,316)),'experience_if_64bit':(i32(b,404)<<32)|u32(b,332),'change_job':u32(b,388)}}

def rc150(b):
    if len(b)<1796 or b[8:16]!=b'RC 1.50\0':raise ValueError('not RC 1.50')
    size,code=struct.unpack_from('<II',b)
    if not 1796<=size<=len(b) or code not in (4,0,0x700000be,0x48470081):raise ValueError('unexpected persistent record')
    if code==4: offset=1780
    else: offset=1788
    result=basic(b); result.update(format='RC 1.50',declared_record_bytes=size,physical_bytes=len(b),layout='candidate',inventory=inventory(b,offset,size,556))
    if result['inventory']['end_offset_exclusive']!=size:raise ValueError('record length mismatch')
    return result

def fragments(b,allowed):
    """Only known character records from saved server-to-client bytes; no session fields exported."""
    marker=b'RC 3.00\0'; pos=0
    while (h:=b.find(marker,pos))>=0:
        pos=h+len(marker); a=h-28
        if a<0 or a+8192>len(b):continue
        size,code,idx,total,n=struct.unpack_from('<IIiii',b,a)
        if (size,code,idx,total,n)!=(8192,0x48470081,0,3,8160):continue
        first=b[a+20:a+20+n]
        name_field=first[16:48]
        name=fixed(name_field)
        if not name or not name.isprintable() or b"\0" not in name_field:continue
        if allowed is not None and name.casefold() not in allowed:continue
        parts=[first];j=a+size
        for expected in (1,2):
            if j+20>len(b):break
            z,op,i,t,l=struct.unpack_from('<IIiii',b,j)
            if op!=code or i!=expected or t!=total or not 0<l<=8160 or z!=l+32 or j+z>len(b):break
            parts.append(b[j+20:j+20+l]);j+=z
        yield b''.join(parts),len(parts)

def rc300(b):
    if b[8:16]!=b'RC 3.00\0':raise ValueError('not RC 3.00')
    declared=u32(b,0)
    if not 5876<=len(b)<=declared<=MAX_RECORD:raise ValueError('invalid record length')
    result=basic(b);result.update(format='RC 3.00',declared_record_bytes=declared,recovered_record_bytes=len(b),missing_tail_bytes=declared-len(b),inventory=inventory(b,5860,len(b),548))
    levels=list(b[508:528]); mastery=list(struct.unpack_from('<20H',b,528))
    result['skills']={'levels_candidate':levels,'mastery_raw_candidate':mastery}
    count=i32(b,856);history=list(struct.unpack_from('<32H',b,792))
    result['quests']={'level_mask_candidate':u32(b,648),'active_codes_candidate':list(struct.unpack_from('<2H',b,760)),'active_words_candidate':list(struct.unpack_from('<7I',b,764)),'history_count_candidate':count,'history_codes_candidate':history[:count] if 0<=count<=32 else None}
    return result

def capture(path,client,names):
    result={'file':Path(path).name,'sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest(),'frame_count':sum(1 for _ in packets(path)),'flows':[],'characters':[]}
    for key,segs in incoming(path,client).items():
        b,dup=reassemble(segs)
        if not b:continue
        result['flows'].append({'server':key[0],'port':key[1],'local_port':key[2],'received_bytes':len(b),'duplicates':dup})
        for rec,n in fragments(b,None if names is None else {x.casefold() for x in names}):
            char=rc300(rec);char['fragments_recovered']=n;result['characters'].append(char)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='cmd',required=True)
    for cmd in ('roster','record'):s.add_parser(cmd).add_argument('file',type=Path)
    a=s.add_parser('capture');a.add_argument('file',type=Path);a.add_argument('--client',required=True);a.add_argument('--name',action='append',help='nome de personagem; omitir para detetar registos compatíveis')
    for a in s.choices.values():a.add_argument('--out',type=Path)
    a=p.parse_args()
    try:
        if a.cmd=='capture':r=capture(a.file,a.client,a.name)
        else:
            if a.file.stat().st_size>MAX_RECORD:raise ValueError('file too large')
            b=a.file.read_bytes();r=roster(b) if a.cmd=='roster' else rc150(b)
        text=json.dumps(r,ensure_ascii=False,indent=2)+'\n'
        if a.out:
            import os;os.umask(0o077)
            with a.out.open('x',encoding='utf-8') as f:f.write(text)
        else:print(text,end='')
    except (OSError,ValueError,struct.error) as e: print('Erro:',e,file=sys.stderr);return 1
    return 0
if __name__=='__main__':sys.exit(main())
