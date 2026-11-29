"""Read-only item field hypotheses, derived from Summit Win32, not Reloaded specs."""
import math
import struct

SLOTS = {0:'inventory', 1:'right_hand', 2:'left_hand', 3:'armor',
         4:'amulet', 5:'right_ring', 6:'left_ring', 7:'sheltom', 8:'armlet',
         9:'gloves', 10:'boots', 11:'potion_1', 12:'potion_2', 13:'potion_3',
         14:'costume', 15:'left_earring', 16:'right_earring'}

# Offsets relative to sRECORD_ITEM, not sITEMINFO. Four-byte Win32 alignment.
EARLY = {
    'durability':(36,'2h'), 'resistance':(92,'8h'), 'sight':(108,'i'),
    'damage':(116,'2h'), 'shooting_range':(120,'i'), 'attack_speed':(124,'i'),
    'attack_rating':(128,'i'), 'critical_hit':(132,'i'), 'absorption':(136,'f'),
    'defense':(140,'i'), 'block_rating':(144,'f'), 'movement_speed':(148,'f'),
    'potion_space':(152,'i'), 'magic_mastery':(156,'f'), 'mana_regen':(160,'f'),
    'life_regen':(164,'f'), 'stamina_regen':(168,'f'), 'increase_life':(172,'f'),
    'increase_mana':(176,'f'), 'increase_stamina':(180,'f'), 'required_level':(184,'i'),
    'required_strength':(188,'i'), 'required_spirit':(192,'i'), 'required_talent':(196,'i'),
    'required_agility':(200,'i'), 'required_health':(204,'i'),
}
# sITEM_SPECIAL, corroborated by six RC 3.00 photos for a subset.
SPECIAL = {
    'spec_job_mask_raw':(260,'I'), 'spec_absorption':(264,'f'),
    'spec_defense':(268,'i'), 'spec_movement_speed':(272,'f'),
    'spec_block_rating':(276,'f'), 'spec_attack_speed':(280,'i'),
    'spec_critical_hit':(284,'i'), 'spec_shooting_range':(288,'i'),
    'spec_magic_bonus':(292,'f'), 'spec_resistance':(296,'8h'),
    'spec_level_attack_resistance':(312,'8h'), 'spec_level_mana':(328,'i'),
    'spec_level_life':(332,'i'), 'spec_level_attack_rating_divisor':(336,'i'),
    'spec_level_damage':(340,'2h'), 'spec_mana_regen':(344,'f'),
    'spec_life_regen':(348,'f'), 'spec_stamina_regen':(352,'f'),
}

TAIL_SUMMIT = {'item_kind_code':(484,'I'), 'item_kind_mask':(488,'I'),
               'aging_num':(492,'2h'), 'aging_count':(496,'2h'),
               'aging_protect':(500,'2h'), 'mix_type':(552,'i')}

# RC 3.00: same offsets as Summit through 496; observed on the real captures.
# Offset 500 onward is not interpreted: the tail differs and may contain integrity data.
TAIL_RC300 = {k: TAIL_SUMMIT[k] for k in ('item_kind_code','item_kind_mask','aging_num','aging_count')}

def decode_candidates(record):
    """Decode candidate gameplay fields, never integrity or session fields."""
    if len(record) not in (548,556):
        raise ValueError('unsupported item length')
    fields = {**EARLY, **SPECIAL}
    if len(record)==556:
        fields.update(TAIL_SUMMIT)
    else:
        fields.update(TAIL_RC300)
    values = {}
    invalid = []
    for key,(offset,fmt) in fields.items():
        vals=struct.unpack_from('<'+fmt,record,offset)
        if any(isinstance(v,float) and not math.isfinite(v) for v in vals):
            values[key]=None; invalid.append(key)
        else:
            values[key]=vals[0] if len(vals)==1 else list(vals)
    return {'profile':'rc300-summit-aligned-candidate' if len(record)==548 else 'summit-win32-556',
            'confidence':'candidate', 'fields':values, 'nonfinite_fields':invalid,
            'aging_mixing_layout':'partial_candidate' if len(record)==548 else 'candidate'}


def decode_rc300_prefix(record):
    """Decode only fields wholly contained in a short RC3.00 item prefix.

    Missing bytes remain absent (not zero). This is evidence, never a full item.
    """
    if not 16 <= len(record) < 548:
        raise ValueError('expected incomplete RC3.00 item prefix')
    values, invalid, missing = {}, [], []
    for key, (offset, fmt) in {**EARLY, **SPECIAL, **TAIL_RC300}.items():
        if offset + struct.calcsize('<'+fmt) > len(record):
            missing.append(key); continue
        vals = struct.unpack_from('<'+fmt, record, offset)
        if any(isinstance(v,float) and not math.isfinite(v) for v in vals):
            values[key]=None; invalid.append(key)
        else:
            values[key]=vals[0] if len(vals)==1 else list(vals)
    return {'profile':'rc300-summit-aligned-candidate','confidence':'partial_prefix_candidate',
            'fields':values,'missing_fields':missing,'nonfinite_fields':invalid}
