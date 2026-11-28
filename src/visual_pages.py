"""Merge manually transcribed distributor pages by explicitly supplied row index.
Do not infer a page index from an item's name, or collapse legitimate duplicates.
"""

def merge_pages(pages, total, capacity):
    if type(total) is not int or type(capacity) is not int or not 0<=total<=capacity:
        raise ValueError('invalid visual counter')
    entries={}
    for page in pages:
        if page['displayed_total']!=total or page['capacity']!=capacity:
            raise ValueError('different visual counter; do not merge sessions')
        start=page['start_index']
        if type(start) is not int or start<0 or start+len(page['items'])>total:
            raise ValueError('invalid page range')
        for i,row in enumerate(page['items'],start):
            name=row['name']; qty=row['quantity']; exp=row.get('expires_in_days_at_capture')
            if not isinstance(name,str) or not name.strip() or type(qty) is not int or qty<=0 or (exp is not None and (type(exp) is not int or exp<0)):
                raise ValueError('invalid visual entry')
            candidate={'entry_index':i,'name':name,'quantity':qty,'expires_in_days_at_capture':exp}
            if i in entries:
                prior=entries[i]
                if prior['name']!=name or prior['quantity']!=qty or (prior['expires_in_days_at_capture'] is not None and exp is not None and prior['expires_in_days_at_capture']!=exp):
                    raise ValueError('conflicting visual row '+str(i))
                if exp is None: candidate['expires_in_days_at_capture']=prior['expires_in_days_at_capture']
            entries[i]=candidate
    return {'entries':[entries[i] for i in sorted(entries)],'displayed_total':total,'capacity':capacity,
            'missing_entries':total-len(entries),'status':'complete_visual' if len(entries)==total else 'partial_visual'}
