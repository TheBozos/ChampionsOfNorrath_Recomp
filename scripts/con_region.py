"""Prepare the local EE image and native bindings for a European disc."""
from collections import namedtuple
import hashlib
from pathlib import Path
import struct
import sys

Region = namedtuple('Region', 'column gp data_start data_end sha1 overlay_sha1')
EUROPE = {
    'SLES_523.25': Region(1, 0x4a1af0, 0x11950f8, 0x11faa10,
                          'a56d64cee2094b206c9224e60a8516526945cb9a', 'd0844664dbc2fb8a4477e8c6d0564b61612247ad'),
    'SLES_523.73': Region(2, 0x4a39f0, 0x11951d0, 0x11fab10,
                          '6e6ac7027cc8c477a049afa32cc0b6ba3f2d8d9f', 'afe466a9844f3445141b92d5c90ea9cb4080c80a'),
}
SRS = 0x1000000
SECTION = struct.Struct('<10I')
SEGMENT = struct.Struct('<8I')


def image(elf, overlay, symbols, region):
    data = bytearray(elf)
    phoff, shoff = struct.unpack_from('<II', data, 28)
    phsize, phnum, shsize, shnum, strings = struct.unpack_from('<5H', data, 42)
    if phsize != SEGMENT.size or shsize != SECTION.size:
        raise ValueError('unexpected ELF header sizes')
    sections = [list(SECTION.unpack_from(data, shoff + i * shsize)) for i in range(shnum)]
    names = sections[strings]
    table = data[names[4]:names[4] + names[5]]

    def append(blob):
        data.extend(bytes(-len(data) % 16))
        start = len(data)
        data.extend(blob)
        return start

    def section(name, kind, flags, address, offset, size, link=0, info=0, align=1, stride=0):
        sections.append([len(table), kind, flags, address, offset, size, link, info, align, stride])
        table.extend(name.encode('ascii') + b'\0')

    for pos in range(phoff, phoff + phsize * phnum, phsize):
        kind, _, addr, physical, size, memory, flags, align = SEGMENT.unpack_from(data, pos)
        if kind == 1 and physical == SRS and addr == size == memory == 0:
            start = append(overlay)
            SEGMENT.pack_into(data, pos, kind, start, SRS, SRS, len(overlay), len(overlay), flags, align)
            section('.srs', 1, 7, SRS, start, len(overlay), align=16)
            break
    else:
        raise ValueError('missing empty PSRS segment')

    names_blob = bytearray(1)
    entries = bytearray(16)
    # The overlay has a block of tables between code ranges. STT_OBJECT keeps it out of code discovery.
    entries.extend(struct.pack('<IIIBBH', 0, region.data_start, region.data_end - region.data_start, 0x11, 0, shnum))
    for pc, name in symbols:
        entries.extend(struct.pack('<IIIBBH', len(names_blob), pc, 0, 0x12, 0, shnum if pc >= SRS else 1))
        names_blob.extend(name.encode('ascii') + b'\0')
    section('.strtab', 3, 0, 0, append(names_blob), len(names_blob))
    section('.symtab', 2, 0, 0, append(entries), len(entries), shnum + 1, 1, 4, 16)
    names[4], names[5] = append(table), len(table)
    start = append(b''.join(SECTION.pack(*row) for row in sections))
    struct.pack_into('<I', data, 32, start)
    struct.pack_into('<H', data, 48, len(sections))
    return data


def mapping(bindings, col):
    result = {}
    for line in bindings.read_text(encoding='ascii').splitlines():
        row = line.partition('#')[0].split()
        if row:
            usa = int(row[0], 16)
            if usa in result:
                raise ValueError(f'duplicate CoN address {row[0]}')
            result[usa] = int(row[col], 16), row[3]
    return result


def prepare(boot, psrs, bindings, output):
    region = EUROPE[boot.name]
    elf, overlay = boot.read_bytes(), psrs.read_bytes()
    for path, data, digest in [(boot, elf, region.sha1), (psrs, overlay, region.overlay_sha1)]:
        if hashlib.sha1(data).hexdigest() != digest:
            raise ValueError(f'{path} does not match the supported {boot.name} disc')
    addresses = mapping(bindings, region.column)
    symbols = [(pc, name.lstrip("@")) for pc, name in addresses.values() if name != '-']
    output.mkdir(parents=True, exist_ok=True)
    (output / boot.name).write_bytes(image(elf, overlay, symbols, region))
    declarations = [
        f'inline constexpr char boot[] = "{boot.name}";',
        f'inline constexpr char tag[] = "{boot.name.replace("_", "-").replace(".", "")}";',
        f'inline constexpr int32_t gp = 0x{region.gp:x};',
        'constexpr uint32_t address(uint32_t usa) {',
        '    switch (usa) {',
    ]
    calls = []
    for usa, (pc, name) in addresses.items():
        declarations.append(f'    case 0x{usa:x}: return 0x{pc:x};')
        if name.startswith('@'):
            name = name[1:]
            calls.append(f'inline constexpr auto &{name}_0x{usa:x} = {name}_0x{pc:x};')
    declarations += ['    default: throw "unknown CoN address";', '    }', '}']
    (output / 'con_addresses.h').write_text('\n'.join(declarations) + '\n', encoding='ascii')
    (output / 'con_calls.h').write_text('\n'.join(calls) + '\n', encoding='ascii')


if __name__ == '__main__':
    prepare(*map(Path, sys.argv[1:]))
