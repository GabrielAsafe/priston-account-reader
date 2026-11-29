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


def merge_stacks(pages, displayed_total, capacity, *, expected_stacks=None, operator_confirmed_end=False):
    """A counter is not a row count. Keep it independent from visual stack quantities.

    Pages use absolute zero-based stack indices in a single operator-selected
    snapshot. Overlapping rows are observations of the same stack, not additions.
    A new row at another index is never deduplicated by name alone.
    """
    if type(displayed_total) is not int or type(capacity) is not int or not 0 <= displayed_total <= capacity:
        raise ValueError('invalid visual counter')
    if type(operator_confirmed_end) is not bool:
        raise ValueError('invalid end confirmation')
    if expected_stacks is not None and (type(expected_stacks) is not int or not 0 <= expected_stacks <= 10000):
        raise ValueError('invalid expected stack count')
    if not pages or not any(p.get('displayed_total') == displayed_total and p.get('capacity') == capacity for p in pages):
        raise ValueError('at least one page must show the counter')
    limit = expected_stacks if expected_stacks is not None else 10000
    normalized = []
    for p in pages:
        if p.get('displayed_total') not in (None, displayed_total) or p.get('capacity') not in (None, capacity):
            raise ValueError('conflicting counter')
        if not p['items']:
            raise ValueError('empty page')
        normalized.append({**p, 'displayed_total':limit, 'capacity':limit})
    result = merge_pages(normalized, limit, limit)
    entries = result['entries']
    observed = len(entries)
    units = sum(x['quantity'] for x in entries)
    complete = operator_confirmed_end and expected_stacks is not None and observed == expected_stacks
    return {'entries':entries,'displayed_total':displayed_total,'capacity':capacity,
            'counter_semantics':'unknown','observed_stacks':observed,'observed_units':units,
            'expected_stacks':expected_stacks,'missing_entries':None if expected_stacks is None else expected_stacks-observed,
            'operator_confirmed_end':operator_confirmed_end,
            'counter_equals_units':displayed_total==units,'counter_equals_stacks':displayed_total==observed,
            'status':'complete_visual_operator_confirmed' if complete else 'partial_visual',
            'binary_complete':False}
