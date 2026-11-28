#!/usr/bin/env python3
"""Priston Account Reader v11: conversão local de capturas autorizadas, sem rede."""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src'))
import reader
import exporter
import revalidate
import validate_aging
import warehouse
import universal


def import_captures(paths, client, names, out):
    """Read selected gameplay snapshots, never inherit historical annotations."""
    ipaddress.IPv4Address(client)
    allowed = None if names is None else {n.casefold() for n in names}
    if allowed is not None and (not allowed or '' in allowed):
        raise ValueError('indica pelo menos um nome de personagem')
    if out.exists():
        raise FileExistsError('a pasta de saída já existe')
    records, sources, observations = {}, {}, []
    seen = set()
    for path in paths:
        path = Path(path)
        if path.suffix.lower() != '.pcapng' or path.stem.lower().startswith('login'):
            raise ValueError('seleciona apenas PCAPNG de jogo, não de login')
        result = reader.capture(path, client, names)
        digest = result['sha256']
        if digest in seen:
            continue
        seen.add(digest)
        observations.append({'file': path.name, 'sha256': digest, 'character_count': len(result['characters'])})
        for char in result['characters']:
            key = char['name'].casefold()
            if allowed is not None and key not in allowed:
                raise ValueError('personagem não solicitada')
            if key in records and char != records[key]:
                raise ValueError('capturas divergentes para '+char['name']+'; exporta cada sessão separadamente')
            records[key] = char
            sources.setdefault(key, [])
            source = {'file': path.name, 'sha256': digest, 'kind': 'offline_capture'}
            if source not in sources[key]:
                sources[key].append(source)
    missing = set() if allowed is None else allowed - records.keys()
    if missing:
        raise ValueError('sem registo compatível para: '+', '.join(sorted(missing)))
    if not records:
        raise ValueError('nenhum registo de personagem compatível na captura')
    data = {'schema_version': '8.0', 'complete_account': False, 'playable_save': False,
            'confidence_note': 'Capturas novas: campos binários candidatos; nenhuma confirmação visual histórica herdada. Agrupamento explicitamente indicado pelo operador, não prova de conta.',
            'observations': observations,
            'characters': [exporter.normalize(records[k], sources[k]) for k in sorted(records)]}
    os.umask(0o077)
    exporter.write_export(data, out)
    revalidate.write_stats(data, out/'item-stats.csv')
    (out/'SHA256SUMS.txt').write_text(''.join(f'{exporter.digest(p)}  {p.name}\n' for p in sorted(out.iterdir()) if p.name != 'SHA256SUMS.txt'), encoding='utf-8')
    return data


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    a = sub.add_parser('backup', help='converter PCAPNG de jogo sem backup anterior')
    a.add_argument('captures', nargs='+', type=Path)
    a.add_argument('--client', required=True, help='IPv4 do computador na captura (não IP atual)')
    a.add_argument('--name', action='append', help='filtro de nome opcional; omitir para detetar personagens nos registos de jogo')
    a.add_argument('--out', type=Path, required=True)
    w = sub.add_parser('armazem', help='recuperar fragmento conhecido do armazém offline')
    w.add_argument('capture', type=Path)
    w.add_argument('--client', required=True)
    w.add_argument('--out', type=Path, required=True)
    h = sub.add_parser('historico', help='reproduzir validação da v7 com as oito capturas originais')
    h.add_argument('--captures', type=Path, required=True)
    h.add_argument('--manifest', type=Path, required=True)
    h.add_argument('--client', required=True)
    h.add_argument('--out', type=Path, required=True)
    u = sub.add_parser('universal', help='exportar backup portátil por conta selecionada')
    u.add_argument('file', type=Path)
    u.add_argument('--character', action='append', required=True)
    u.add_argument('--warehouse', type=Path)
    u.add_argument('--observation', type=int)
    u.add_argument('--out', type=Path, required=True)
    s = sub.add_parser('mostrar', help='resumo de um backup exportado')
    s.add_argument('file', type=Path)
    args = p.parse_args(argv)
    try:
        if args.command == 'universal':
            data = universal.build(args.file, args.character, args.warehouse, args.observation)
            os.umask(0o077)
            with args.out.open('x', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
            print(f"{len(data['characters'])} personagens; backup universal: {args.out}")
            return 0
        if args.command == 'armazem':
            report = warehouse.export(args.capture, args.client, args.out)
            print(f"Armazém: {report['status']}; {len(report['observations'])} observações")
            for o in report['observations']:
                print(f"{o['complete_item_records']} registos completos; {int(o['partial_item'] is not None)} parcial; gold desconhecido")
            print(f'Exportação: {args.out}')
            return 0
        if args.command == 'backup':
            data = import_captures(args.captures, args.client, args.name, args.out)
        elif args.command == 'historico':
            report = validate_aging.run(args.captures, args.manifest, ROOT/'results/personagens-recuperadas.json', ROOT/'evidence/visual-v7/observations.json', args.client, args.out)
            data = exporter.load(args.out/'account.json')
            print(f"Validação visual: {report['checks_matched']}/{report['checks_total']}; aging: {report['aging_matched']}/{report['aging_total']}")
            if report['checks_matched'] != report['checks_total'] or report['aging_matched'] != report['aging_total'] or report['items_matched'] != len(report['items']):
                raise ValueError('validação visual divergente; consultar relatório')
        else:
            data = exporter.load(args.file)
        for c in data['characters']:
            print(f"{c['name']} | nível {c['level']} | classe {c['job_code']} | gold {c['gold']} | {c['inventory']['record_count']} registos")
        print(f"{len(data['characters'])} personagens; {sum(c['inventory']['record_count'] for c in data['characters'])} registos")
        if args.command != 'mostrar':
            print(f'Backup: {args.out}')
    except (OSError, ValueError, KeyError, TypeError, IndexError, reader.struct.error) as e:
        print(f'Erro: {e}', file=sys.stderr)
        return 1
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
