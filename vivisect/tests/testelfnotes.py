import struct
import unittest

import Elf
import Elf.elf_lookup as elf_lookup


def build_elf64(sections):
    """
    Build a minimal little-endian ELF64 image with no program headers.
    sections is a list of (name, sh_type, data) tuples.
    """
    shstrtab = b"\x00"
    nameoffs = []
    for name, _, _ in sections + [(".shstrtab", elf_lookup.SHT_STRTAB, None)]:
        nameoffs.append(len(shstrtab))
        shstrtab += name.encode() + b"\x00"

    body = b""
    secinfo = []
    for (name, shtype, data), nameoff in zip(sections, nameoffs):
        secinfo.append((nameoff, shtype, 64 + len(body), len(data)))
        body += data
    secinfo.append((nameoffs[-1], elf_lookup.SHT_STRTAB, 64 + len(body), len(shstrtab)))
    body += shstrtab

    shoff = 64 + len(body)
    shnum = len(secinfo) + 1
    ident = b"\x7fELF" + bytes([2, 1, 1]) + b"\x00" * 9
    ehdr = ident + struct.pack(
        "<HHIQQQIHHHHHH", elf_lookup.ET_EXEC, elf_lookup.EM_X86_64, 1, 0, 0, shoff, 0, 64, 56, 0, 64, shnum, shnum - 1
    )

    shdrs = b"\x00" * 64
    for nameoff, shtype, off, size in secinfo:
        shdrs += struct.pack("<IIQQQQIIQQ", nameoff, shtype, 0, 0, off, size, 0, 0, 1, 0)

    return ehdr + body + shdrs


def note(name, ntype, desc):
    pad = lambda b: b + b"\x00" * (-len(b) % 4)
    return struct.pack("<III", len(name), len(desc), ntype) + pad(name) + pad(desc)


class ElfNotesTest(unittest.TestCase):

    def test_valid_note(self):
        buildid = bytes(range(20))
        elf = Elf.elfFromBytes(
            build_elf64(
                [
                    (".note.gnu.build-id", elf_lookup.SHT_NOTE, note(b"GNU\x00", 3, buildid)),
                ]
            )
        )
        notes = list(elf.getNotes())
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0].name, b"GNU\x00")
        self.assertEqual(notes[0].ntype, 3)
        self.assertEqual(len(notes[0].desc), 20)  # bytes

    def test_corrupt_note_sizes(self):
        # A non-note section that happens to be named .note.* becomes SHT_NOTE.
        # Here descsz reads as 0x7a7a7a7a ("zzzz"); parsing it used to allocate
        # ~512 million desc elements and exhaust memory.
        bogus = b"\x04\x00\x00\x00" + b"zzzz" + b"\x01\x00\x00\x00" + b"ABC\x00"
        elf = Elf.elfFromBytes(
            build_elf64(
                [
                    (".note.bogus", elf_lookup.SHT_NOTE, bogus),
                    (".note.gnu.build-id", elf_lookup.SHT_NOTE, note(b"GNU\x00", 3, bytes(20))),
                ]
            )
        )
        with self.assertLogs("Elf", level="WARNING") as logs:
            notes = list(elf.getNotes())
        self.assertIn("corrupt note in .note.bogus", logs.output[0])
        # the valid note in the following section is still returned
        self.assertEqual([n.ntype for n in notes], [3])
