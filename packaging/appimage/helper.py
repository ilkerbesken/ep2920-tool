#!/usr/bin/env python3
# epson-tool — AppImage derleme yardımcısı (yalnızca Python standart kitaplığı; Python >= 3.6).
#
# build.sh tarafından "python3 -I helper.py <komut> ..." biçiminde çağrılır:
#
#   extract-runtime KAYNAK.AppImage ÇIKTI
#       Tip 2 bir AppImage'ın başındaki çalışma zamanı (runtime) ELF'ini ayıklar. Kaynak dosya
#       yalnızca OKUNUR. Kopyada .upd_info/.sha256_sig/.sig_key/.digest_md5 bölümleri sıfırlanır
#       (kaynak AppImage'ın güncelleme bilgisi/imzası bizim AppImage'a taşınmasın).
#
#   copy-qt-plugins KAYNAK_PLUGINS HEDEF_PLUGINS
#       Qt eklentilerinden yalnızca izin listesindekileri (PLUGIN_ALLOW) kopyalar (--local modu).
#
#   prune-pyqt6 PYQT6_DİZİNİ
#       PyQt6 paketinden main.py'nin kullanmadığı bağlamaları (yalnızca QtCore/QtGui/QtWidgets kalır),
#       .pyi/uic/lupdate/bindings dosyalarını ve — PyPI tekerleği düzeninde (PyQt6/Qt6/) — izin
#       listesi dışındaki eklentileri, qml/translations dizinlerini ve hiçbir kalan modül/eklenti
#       tarafından DT_NEEDED ile istenmeyen Qt kitaplıklarını siler.
#
#   bundle-libs --appdir APPDIR --exclude EXCLUDELIST [--libdir usr/lib]
#       AppDir'deki tüm ELF dosyalarının DT_NEEDED bağımlılıklarını izler; AppDir dışında çözülen ve
#       excludelist'te olmayan her kitaplığı APPDIR/usr/lib içine kopyalar. Çözülemeyenleri ve
#       host'tan beklenenleri (excludelist eşleşmeleri) raporlar.

import argparse
import fnmatch
import hashlib
import os
import re
import shutil
import stat
import struct
import subprocess
import sys

PROG = "appimage/helper.py"

# main.py yalnızca bunları içe aktarır (QtWidgets/QtCore/QtGui) — bkz. packaging/common/DEPENDENCIES.md
KEEP_BINDINGS = ("QtCore", "QtGui", "QtWidgets")

# Qt eklenti izin listesi: kategori -> dosya adı kalıpları. Yalnızca Qt'nin kendi eklentileri;
# GTK3 platform teması (host GTK3 yığını gerektirir), KDE/LXQt temaları, layer-shell vb. alınmaz.
PLUGIN_ALLOW = {
    "platforms": ("libqxcb.so", "libqwayland*.so", "libqoffscreen.so", "libqminimal.so"),
    "platforminputcontexts": ("libcomposeplatforminputcontextplugin.so",
                              "libibusplatforminputcontextplugin.so"),
    "xcbglintegrations": ("libqxcb-*-integration.so",),
    "wayland-decoration-client": ("libbradient.so", "libadwaita.so"),
    "wayland-graphics-integration-client": ("*.so",),
    "wayland-shell-integration": ("libxdg-shell.so", "libwl-shell-plugin.so",
                                  "libfullscreen-shell-v1.so", "libivi-shell.so", "libqt-shell.so"),
    "imageformats": ("libqgif.so", "libqico.so", "libqjpeg.so", "libqsvg.so"),
    "iconengines": ("libqsvgicon.so",),
    "platformthemes": ("libqxdgdesktopportal.so",),
}

# PyPI tekerleğindeki PyQt6/Qt6 altında tamamen gereksiz dizinler
QT6_DROP_DIRS = ("qml", "translations", "libexec", "resources", "metatypes", "mkspecs", "include")


def log(msg):
    sys.stderr.write("%s: %s\n" % (PROG, msg))


def die(msg, code=1):
    sys.stderr.write("%s: HATA: %s\n" % (PROG, msg))
    sys.exit(code)


# ----------------------------------------------------------------------------- ELF okuma

ELF_MAGIC = b"\x7fELF"
PT_LOAD, PT_DYNAMIC = 1, 2
DT_NULL, DT_NEEDED, DT_STRTAB, DT_STRSZ, DT_SONAME, DT_RPATH, DT_RUNPATH = 0, 1, 5, 10, 14, 15, 29


def read_elf(path):
    """ELF64 LE dinamik bilgisi: {'needed': [...], 'soname', 'rpath', 'runpath'}; ELF değilse None."""
    try:
        with open(path, "rb") as f:
            ident = f.read(16)
            if len(ident) < 16 or ident[:4] != ELF_MAGIC:
                return None
            if ident[4] != 2 or ident[5] != 1:          # yalnızca ELFCLASS64 + little endian
                return None
            hdr = f.read(48)
            if len(hdr) < 48:
                return None
            (e_type, _mach, _ver, _entry, e_phoff, _shoff, _flags, _ehsize,
             e_phentsize, e_phnum, _shentsize, _shnum, _shstrndx) = struct.unpack("<HHIQQQIHHHHHH", hdr)
            if e_type not in (2, 3):                   # ET_EXEC, ET_DYN
                return None
            info = {"needed": [], "soname": None, "rpath": None, "runpath": None}
            f.seek(e_phoff)
            ph = f.read(e_phentsize * e_phnum)
            loads, dyn = [], None
            for i in range(e_phnum):
                p_type, _pf, p_offset, p_vaddr, _pp, p_filesz, _pm, _pa = struct.unpack_from(
                    "<IIQQQQQQ", ph, i * e_phentsize)
                if p_type == PT_LOAD:
                    loads.append((p_vaddr, p_offset, p_filesz))
                elif p_type == PT_DYNAMIC:
                    dyn = (p_offset, p_filesz)
            if dyn is None:
                return info                            # statik
            f.seek(dyn[0])
            data = f.read(dyn[1])
            entries, strtab, strsz = [], None, None
            for i in range(len(data) // 16):
                tag, val = struct.unpack_from("<qQ", data, i * 16)
                if tag == DT_NULL:
                    break
                entries.append((tag, val))
                if tag == DT_STRTAB:
                    strtab = val
                elif tag == DT_STRSZ:
                    strsz = val
            if strtab is None:
                return info
            off = None
            for vaddr, poff, fsz in loads:
                if vaddr <= strtab < vaddr + fsz:
                    off = strtab - vaddr + poff
                    break
            if off is None:
                return info
            f.seek(off)
            strdata = f.read(strsz if strsz else 1 << 20)

            def s(i):
                end = strdata.find(b"\0", i)
                return strdata[i:end if end >= 0 else len(strdata)].decode("utf-8", "replace")

            for tag, val in entries:
                if tag == DT_NEEDED:
                    info["needed"].append(s(val))
                elif tag == DT_SONAME:
                    info["soname"] = s(val)
                elif tag == DT_RPATH:
                    info["rpath"] = s(val)
                elif tag == DT_RUNPATH:
                    info["runpath"] = s(val)
            return info
    except (OSError, struct.error):
        return None


def iter_files(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            yield os.path.join(dirpath, name)


def is_inside(path, root):
    path = os.path.realpath(path)
    root = os.path.realpath(root)
    return path == root or path.startswith(root + os.sep)


def remove(path):
    if os.path.isdir(path) and not os.path.islink(path):
        shutil.rmtree(path)
    else:
        os.remove(path)


# ----------------------------------------------------------------------------- extract-runtime

def cmd_extract_runtime(args):
    src, out = args.source, args.output
    try:
        with open(src, "rb") as f:
            head = f.read(64)
            if len(head) < 64 or head[:4] != ELF_MAGIC or head[4] != 2 or head[5] != 1:
                die("ELF64 değil: %s" % src)
            if head[8:11] != b"AI\x02":
                die("tip 2 AppImage değil (AppImage sihirli baytı yok): %s" % src)
            shoff, = struct.unpack_from("<Q", head, 0x28)
            shentsize, shnum, shstrndx = struct.unpack_from("<HHH", head, 0x3A)
            size = shoff + shentsize * shnum            # runtime'ın kendi hesapladığı ofset
            if not (4096 < size < 64 * 1024 * 1024):
                die("beklenmeyen runtime boyutu %d: %s" % (size, src))
            f.seek(0)
            data = bytearray(f.read(size))
            magic = f.read(4)
    except OSError as exc:
        die("okunamadı: %s (%s)" % (src, exc))
    if len(data) != size or magic != b"hsqs":
        die("runtime sonunda squashfs bulunamadı (ofset %d): %s" % (size, src))

    secs = [struct.unpack_from("<IIQQQQIIQQ", data, shoff + i * shentsize) for i in range(shnum)]
    stroff, strsz = secs[shstrndx][4], secs[shstrndx][5]
    names = bytes(data[stroff:stroff + strsz])
    found = {}
    for sec in secs:
        end = names.find(b"\0", sec[0])
        name = names[sec[0]:end].decode("ascii", "replace")
        found[name] = (sec[4], sec[5])
    for required in (".upd_info", ".digest_md5"):
        if required not in found:
            die("runtime'da %s bölümü yok (appimagetool bunu gerektirir): %s" % (required, src))
    for name in (".upd_info", ".sha256_sig", ".sig_key", ".digest_md5"):
        if name in found:
            off, length = found[name]
            data[off:off + length] = b"\0" * length

    tmp = out + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.chmod(tmp, 0o644)
    os.replace(tmp, out)
    log("runtime ayıklandı: %s (%d bayt, sha256 %s) <- %s"
        % (out, size, hashlib.sha256(bytes(data)).hexdigest(), src))


# ----------------------------------------------------------------------------- Qt eklentileri

def plugin_allowed(category, filename):
    pats = PLUGIN_ALLOW.get(category)
    return bool(pats) and any(fnmatch.fnmatchcase(filename, p) for p in pats)


def cmd_copy_qt_plugins(args):
    src, dst = args.source, args.dest
    if not os.path.isdir(src):
        die("Qt eklenti dizini yok: %s" % src)
    n = 0
    for category in sorted(PLUGIN_ALLOW):
        cdir = os.path.join(src, category)
        if not os.path.isdir(cdir):
            continue
        for name in sorted(os.listdir(cdir)):
            path = os.path.join(cdir, name)
            if os.path.isfile(path) and plugin_allowed(category, name):
                os.makedirs(os.path.join(dst, category), exist_ok=True)
                shutil.copy2(os.path.realpath(path), os.path.join(dst, category, name))
                n += 1
    if n == 0:
        die("hiç Qt eklentisi kopyalanmadı (%s)" % src)
    log("%d Qt eklentisi kopyalandı -> %s" % (n, dst))


def cmd_prune_pyqt6(args):
    pkg = args.pyqt6_dir
    if not os.path.isfile(os.path.join(pkg, "__init__.py")):
        die("PyQt6 paketi değil: %s" % pkg)
    removed = []

    # 1) bağlamalar ve geliştirme dosyaları
    for name in sorted(os.listdir(pkg)):
        path = os.path.join(pkg, name)
        base = name.split(".", 1)[0]
        drop = False
        if name in ("bindings", "uic", "lupdate"):
            drop = True
        elif name.endswith(".pyi"):
            drop = True
        elif name.startswith("Qt") and name.endswith(".so") and base not in KEEP_BINDINGS:
            drop = True
        if drop:
            remove(path)
            removed.append(name)
    for keep in KEEP_BINDINGS:
        if not any(n.startswith(keep + ".") and n.endswith(".so") for n in os.listdir(pkg)):
            die("gerekli bağlama yok: PyQt6.%s (%s)" % (keep, pkg))

    # 2) PyPI tekerleği düzeni: PyQt6/Qt6/{lib,plugins,...}
    qt = os.path.join(pkg, "Qt6")
    nlib = 0
    if os.path.isdir(qt):
        for d in QT6_DROP_DIRS:
            if os.path.exists(os.path.join(qt, d)):
                remove(os.path.join(qt, d))
                removed.append("Qt6/" + d)
        plugins = os.path.join(qt, "plugins")
        if os.path.isdir(plugins):
            for category in sorted(os.listdir(plugins)):
                cdir = os.path.join(plugins, category)
                if category not in PLUGIN_ALLOW or not os.path.isdir(cdir):
                    remove(cdir)
                    removed.append("Qt6/plugins/" + category)
                    continue
                for name in sorted(os.listdir(cdir)):
                    if not plugin_allowed(category, name):
                        remove(os.path.join(cdir, name))
                        removed.append("Qt6/plugins/%s/%s" % (category, name))
        lib = os.path.join(qt, "lib")
        if os.path.isdir(lib):
            nlib = prune_unreferenced_libs(pkg, lib, plugins, removed)

    log("PyQt6 budandı: %d öğe silindi%s" % (len(removed), (", %d Qt kitaplığı kaldı" % nlib) if nlib else ""))
    if args.verbose:
        for r in removed:
            log("  - " + r)


def prune_unreferenced_libs(pkg, lib, plugins, removed):
    """lib içindeki, kalan bağlamalar + eklentilerden DT_NEEDED ile ulaşılamayan .so'ları sil."""
    by_soname = {}
    for name in os.listdir(lib):
        path = os.path.join(lib, name)
        if ".so" not in name or not os.path.isfile(path):
            continue
        by_soname.setdefault(name, path)
        info = read_elf(path)
        if info and info["soname"]:
            by_soname.setdefault(info["soname"], path)

    roots = [os.path.join(pkg, n) for n in os.listdir(pkg) if n.endswith(".so")]
    if os.path.isdir(plugins):
        roots += [p for p in iter_files(plugins) if p.endswith(".so")]
    keep, stack, seen = set(), list(roots), set()
    while stack:
        f = stack.pop()
        rf = os.path.realpath(f)
        if rf in seen:
            continue
        seen.add(rf)
        info = read_elf(f)
        if not info:
            continue
        for needed in info["needed"]:
            target = by_soname.get(needed)
            if target:
                keep.add(os.path.realpath(target))
                stack.append(target)

    for name in sorted(os.listdir(lib)):
        path = os.path.join(lib, name)
        if os.path.isdir(path) and not os.path.islink(path):
            if name in ("cmake", "pkgconfig", "metatypes"):
                remove(path)
                removed.append("Qt6/lib/" + name)
            continue
        if name.endswith((".prl", ".la", ".a")):
            remove(path)
            removed.append("Qt6/lib/" + name)
            continue
        if ".so" in name and os.path.realpath(path) not in keep:
            remove(path)
            removed.append("Qt6/lib/" + name)
    return sum(1 for n in os.listdir(lib) if ".so" in n)


# ----------------------------------------------------------------------------- bundle-libs

LDD_RE = re.compile(r"^\s*(\S+)\s+=>\s+(.+?)(?:\s+\(0x[0-9a-fA-F]+\))?\s*$")


def load_excludelist(path):
    pats = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.split("#", 1)[0].strip()
            if line:
                pats.append(line)
    return pats


def ldd(path, env):
    try:
        res = subprocess.run(["ldd", path], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             env=env, universal_newlines=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return {}
    out = {}
    for line in res.stdout.splitlines():
        m = LDD_RE.match(line)
        if m:
            target = m.group(2).strip()
            out[m.group(1)] = None if target == "not found" else target
    return out


def cmd_bundle_libs(args):
    appdir = os.path.realpath(args.appdir)
    libdir = os.path.join(appdir, args.libdir)
    os.makedirs(libdir, exist_ok=True)
    excludes = load_excludelist(args.exclude)
    if shutil.which("ldd") is None:
        die("ldd bulunamadı", 77)

    def excluded(soname):
        return any(fnmatch.fnmatchcase(soname, p) for p in excludes)

    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = libdir + (":" + env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else "")

    def rel(p):
        return os.path.relpath(p, appdir) if is_inside(p, appdir) else p

    queue, seen = [], set()
    for path in iter_files(appdir):
        if os.path.islink(path) or not os.path.isfile(path):
            continue
        if read_elf(path) is not None:
            rp = os.path.realpath(path)
            if rp not in seen:
                seen.add(rp)
                queue.append(rp)

    copied, missing, host = [], {}, {}
    while queue:
        f = queue.pop(0)
        info = read_elf(f)
        if not info or not info["needed"]:
            continue
        resolved = None
        for soname in info["needed"]:
            if excluded(soname):
                host.setdefault(soname, set()).add(rel(f))
                continue
            dest = os.path.join(libdir, soname)
            if os.path.lexists(dest):
                rd = os.path.realpath(dest)
                if rd not in seen:
                    seen.add(rd)
                    queue.append(rd)
                continue
            if resolved is None:
                resolved = ldd(f, env)
            target = resolved.get(soname)
            if target is None or not os.path.exists(target):
                missing.setdefault(soname, set()).add(rel(f))
                continue
            real = os.path.realpath(target)
            if is_inside(real, appdir):
                if real not in seen:
                    seen.add(real)
                    queue.append(real)
                continue
            shutil.copyfile(real, dest)
            os.chmod(dest, 0o755)
            copied.append((soname, real))
            seen.add(os.path.realpath(dest))
            queue.append(os.path.realpath(dest))

    total = sum(os.path.getsize(os.path.join(libdir, s)) for s, _ in copied)
    print("Gömülen kitaplıklar (%d, %.1f MiB) -> %s:" % (len(copied), total / 1048576.0, rel(libdir)))
    for soname, real in sorted(copied):
        print("  + %-40s <- %s" % (soname, real))
    print("Host'tan beklenen kitaplıklar (excludelist; %d):" % len(host))
    for soname in sorted(host):
        print("  = %s" % soname)
    print("Çözülemeyen bağımlılıklar (%d)%s" % (len(missing), ":" if missing else ""))
    for soname in sorted(missing):
        users = sorted(missing[soname])
        more = " (+%d)" % (len(users) - 3) if len(users) > 3 else ""
        print("  ? %-40s <- %s%s" % (soname, ", ".join(users[:3]), more))
    if missing and args.strict:
        sys.exit(1)


# ----------------------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser(prog=PROG, description="epson-tool AppImage derleme yardımcısı")
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("extract-runtime", help="tip 2 AppImage'dan runtime ayıkla")
    p.add_argument("source")
    p.add_argument("output")
    p.set_defaults(func=cmd_extract_runtime)

    p = sub.add_parser("copy-qt-plugins", help="izinli Qt eklentilerini kopyala")
    p.add_argument("source")
    p.add_argument("dest")
    p.set_defaults(func=cmd_copy_qt_plugins)

    p = sub.add_parser("prune-pyqt6", help="PyQt6 paketini buda")
    p.add_argument("pyqt6_dir")
    p.add_argument("-v", "--verbose", action="store_true")
    p.set_defaults(func=cmd_prune_pyqt6)

    p = sub.add_parser("bundle-libs", help="paylaşımlı kitaplık bağımlılıklarını göm")
    p.add_argument("--appdir", required=True)
    p.add_argument("--exclude", required=True, help="excludelist dosyası")
    p.add_argument("--libdir", default="usr/lib")
    p.add_argument("--strict", action="store_true", help="çözülemeyen bağımlılık varsa 1 ile çık")
    p.set_defaults(func=cmd_bundle_libs)

    args = ap.parse_args(argv)
    if not getattr(args, "func", None):
        ap.print_help(sys.stderr)
        return 2
    args.func(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
