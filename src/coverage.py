"""Inspect only framed gameplay traffic and warehouse coverage, without exporting opaque payloads."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import reader
import warehouse


def inspect(paths, client):
    reports=[]
    for path in paths:
        path=Path(path)
        if path.suffix.lower()!='.pcapng' or path.stem.lower().startswith('login'):raise ValueError('gameplay PCAPNG only')
        report={'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'file':path.name,'streams':[]}
        for segments in reader.incoming(path,client).values():
            stream,_=reader.reassemble(segments); observations=[]; frame_count=0; unsupported=0; framing_error=None; previous=None
            try:
                for op,frame in warehouse.frames(stream):
                    frame_count+=1
                    if previous is not None:
                        previous['next_frame']={'opcode':f'0x{op:08X}','bytes':len(frame),'recognized_warehouse_opcode':op==warehouse.OPCODE}
                        previous=None
                    if op!=warehouse.OPCODE:continue
                    try:
                        w=warehouse.first_fragment(frame)
                        previous={k:w[k] for k in ('complete_item_records','partial_record_bytes','fragment_count_expected','fragment_count_decoded','complete_warehouse','warehouse_gold')}
                        observations.append(previous)
                    except ValueError:unsupported+=1
            except ValueError as e:framing_error=str(e)
            report['streams'].append({'frame_count':frame_count,'warehouse_observations':observations,'unsupported_warehouse_frames':unsupported,'framing_error':framing_error})
        reports.append(report)
    return {'schema':'priston.coverage/1','policy':'separate snapshots; opaque frames not decoded; distributor binary profile unknown','captures':reports}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('captures',nargs='+',type=Path);p.add_argument('--client',required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();os.umask(0o077)
    try:
        data=inspect(a.captures,a.client)
        with a.out.open('x',encoding='utf8') as f:json.dump(data,f,indent=2)
        print(f"{len(data['captures'])} independent captures; {a.out}")
    except (ValueError,OSError) as e:p.exit(1,f'{e}\n')

if __name__=='__main__':main()
