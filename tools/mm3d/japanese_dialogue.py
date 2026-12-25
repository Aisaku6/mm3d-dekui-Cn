"""UTF-16 variants for the verified Japanese cartridge, preserving native page controls."""
import hashlib
import json
import re
import struct

import classic_localized_text
from localized_prices import CAPPED
import single_screen_text as text

ORIGINAL = 'e8d5ee49589bd2a33cdb3c22241870ddd4b1f8e0523915f49a2fe9532a0d76a0'
CLASSIC = dict(choices=('是', '否'), pages=[
    '于此，尔可{Color:1}中断{Color:11}冒险（游戏），\n并将其{Color:1}记录（保存）{Color:11}下来。于铭刻着\n冒险记忆之名旁，光之身影将会显现。',
    '那便是待下次承接此记录之时，\n适于{Color:1}此地、此刻，以如今之姿{Color:11}，\n能够重新展开冒险的明证。',
    '{Color:1}警告{Color:11}：再次读取此处记录之后，\n如未经余等记录便行重置，\n留存于此之记录便将遗失……',
    '{Color:11}彼时尔将再度自最初之日清晨起，\n保持最后以《时之歌》记录时之姿，\n重新踏上旅途。',
    '要将迄今为止的冒险{Color:1}保存{Color:11}下来并{Color:1}退出{Color:11}吗？'])
TIMES = ('第一天夜晚', '第二天早晨', '第二天夜晚', '最后的早晨', '最后的夜晚')


def messages(data):
    if hashlib.sha256(data).hexdigest() != ORIGINAL:
        raise ValueError('Unexpected Japanese message archive')
    # 62 unused Japanese rows legitimately have offset = length = 0.
    result = {}
    for i in range(struct.unpack_from('<I', data, 8)[0]):
        mid, offset, size = struct.unpack_from('<H10xII', data, 16+i*20)
        result[mid] = data[offset:offset+size]
    return result


def render(tokens):
    return ''.join(t if isinstance(t, str) else '\x7f'+''.join(map(chr,t)) for t in tokens)


def controls(mid, source, layout, mode):
    start = '选择键' if mode & 1 else '开始键'
    source = source.replace('开始键', start)
    if not layout:
        return source
    select = '开始键' if mode & 1 else '选择键'
    camera = '按下右摇杆' if layout == 2 else '{ZL}键'
    menu = select + '打开菜单\n{L}・{R}选择'
    pages = source.split('\x7f\x02')

    def change(page, value, prefix='', suffix='\x7f1'):
        old = pages[page]
        left = old.index(prefix)+len(prefix) if prefix else 0
        right = old.rindex(suffix)
        pages[page] = old[:left]+render(text.markup(value))+old[right:]

    delay = '\x7f)\n'
    if mid == 0x3e:
        change(0, menu+'查看地图。', delay)
        change(1, '{Dpad}移动光标，\n选择楼层。{B}返回。')
    elif mid == 0x43:
        change(0, camera+'架起相机，\n{A}拍照。', delay)
    elif mid == 0x4c:
        change(1, '用十字键右拿起乐器，\n{A}・{X}・{Y}・{L}・{R}演奏，\n{B}停止。')
    elif mid == 0x170d:
        change(0, camera+'架起相机\n{A}拍照。只能保存一张', '\x7f\x01', '\x7f,')
    elif mid == 0x78:
        change(2, menu+'选择面具。')
        change(3, '按十字键下戴上面具。\n再按一次可摘下面具。')
    elif mid == 0xff:
        change(0, '选择道具并按{A}确定。\n按{B}取消。', suffix='\x7f+')
    elif mid == 0x26b:
        change(1, menu+'选择道具。')
        change(2, '{Stick}选择道具，\n{X}或{Y}设置。')
        change(3, 'Ⅰ用{ZL}、Ⅱ用{ZR}设置。' if layout == 2 else
               '要设置到Ⅰ和Ⅱ，\n按住{ZR}再按{X}或{Y}。')
        change(4, '同样的操作就能使用。很简单吧？')
    elif mid == 0x270:
        change(1, menu+'选择收藏就能确认持有物。')
    elif mid == 0x33f:
        change(4, '{Color:1}事件笔记{Color:11}中选择事件，\n可以确认详细内容。')
    elif mid == 0x9e3:
        change(0, '照相机箱'+camera+'\n架起，{A}拍照。', '\x7f\x01', '\x7f)')
    elif mid == 0xe9b:
        change(0, '保存完毕。')
    elif mid == 0x1bae:
        change(0, '持有的卢比和部分\n道具会{Color:1}消失{Color:11}。', '\x7f\x01')
    elif mid == 0x1d18:
        change(1, '右下角的小地图\n'+('按下左摇杆' if layout == 2 else
               '{ZR}+'+select)+'\n可以切换显示。')
        change(2, menu+'查看地图。')
    elif mid == 0x2056:
        change(0, '想从上次保存处继续的话\n请结束游戏并重新启动，\n然后选择文件。')
    elif mid == 0x575b:
        change(0, '请输入名字', suffix='\x7f\0')
    return '\x7f\x02'.join(pages)


def price(mid, source, meta, factor, spec):
    key = f'{mid:04x}'

    def scale(n):
        return min(n*factor, 500) if mid in CAPPED and n <= 500 else n*factor

    def amount(match):
        n = int(match[0])
        if key in spec['special_literals']:
            n = {90: 100-10*factor, 10: 10*factor}.get(n, n)
        else:
            n = scale(n)
        return ''.join(chr(ord('０')+int(c)) for c in str(n))

    if key in spec['metadata_ids']:
        for bit in (0, 10, 20):
            n = (meta >> bit) & 1023
            if n == 1023:
                continue
            if scale(n) >= 1023:
                raise ValueError('Japanese price exceeds metadata capacity')
            meta = (meta & ~(1023 << bit)) | (scale(n) << bit)
    if mid == 0x3528:
        source = '费用是下注金额的'+('２' if factor == 2 else '３')+'倍。'+source[source.index('\x7f\x01'):]
    else:
        source = re.sub('[０-９]+(?=(?:ルピー|卢比))', amount, source)
        # Map offers use manual full-width spaces before their price column.
        if 0x1d11 <= mid <= 0x1d16:
            source = source.replace('　'*6, '　'*5)
    return source, meta


def ending_credit(result, native, rows):
    # The Japanese credit uses seven blank three-line blocks after the producer.
    entry = native[0x562f].decode('utf-16le')
    pages = entry.split('\x7f\x02')
    blank = '\x7f:\x0b\x7f\x01\x7f\x01'
    if 'Satoru Iwata' not in pages[0] or pages[1:-1] != [blank]*6 or pages[-1] != blank+'\x7f\0':
        raise ValueError('Unexpected Japanese ending credit')
    pages[4] = blank[:-2] + '感谢游玩DekUI！' + blank[-2:]
    payload = '\x7f\x02'.join(pages).encode('utf-16le')
    struct.pack_into('<II', result, rows[0x562f]+12, len(result), len(payload))
    result.extend(payload)
    result.extend(bytes(-len(result) % 4))


def variants(data, native, rows, add):
    spec = json.loads((text.SPEC.parent/'double-prices.json').read_text(encoding='utf-8'))
    ids = {int(k,16) for field in ('literal_ids','metadata_ids','special_literals') for k in spec[field]}
    prompts = {0x3e,0x43,0x4c,0x50,0x78,0xff,0x26b,0x270,0x33f,0x737,0x9e3,0xe9b,
               0x170d,0x1796,0x1bae,0x1d18,0x2056,0x575b}
    for mid in sorted(ids | prompts | {0xc01,0x1b8a}):
        meta, flags = struct.unpack_from('<II', data, rows[mid]+4)
        source = native[mid].decode('utf-16le')
        records = [(meta,flags,native[mid])]
        if mid in ids:
            for factor in (2,3):
                value, updated = price(mid,source,meta,factor,spec)
                records.append((updated,flags,value.encode('utf-16le')))
        elif mid in prompts:
            for i in range(1,12):
                value = controls(mid,source,i//4,i%4)
                records.append((meta,flags,value.encode('utf-16le')))
        elif mid == 0xc01:
            owl = render(classic_localized_text.tokens(CLASSIC))
            resume = render([(39,), '重返约定之地的执圣剑者啊，', (40,), (49,1), (2,), (39,),
                             '如欲再度中断尔之冒险（游戏），', (1,),
                             '便向留存相遇之证的余开口吧。', (40,), (49,0), (0,)])
            records.extend([(meta,flags-1,owl.encode('utf-16le')), (meta,flags,resume.encode('utf-16le'))])
        else:
            # Japanese has three rows. The original choice block uses the last two.
            choices = source[source.index('\x7f\x01'):]
            for dest in TIMES:
                value = render(text.markup('要推进到\n{Color:1}'+dest+'{Color:11}吗？'))
                records.append((meta,flags,(value+choices).encode('utf-16le')))
        add(mid, records)
