"""Read the same shell identities Explorer opens under shell:AppsFolder."""
import ctypes as c
from contextlib import contextmanager
from uuid import UUID


def guid(value):
    return c.create_string_buffer(UUID(value).bytes_le, 16)


APPS_FOLDER = guid("1e87508d-89c2-42f0-8a7e-645a0f50ca58")
SHELL_ITEM = guid("43826d1e-e718-42ee-bc55-a1e261c37bfe")
ENUM_ITEMS = guid("94f60519-2850-4924-aa5a-d15e84868039")
ENUM_SHELL_ITEMS = guid("70629033-e363-4a28-a567-0db78006e6d7")
PTR = c.c_void_p


def method(obj, index, *arguments):
    table = c.cast(obj, c.POINTER(c.POINTER(PTR))).contents
    return c.WINFUNCTYPE(c.c_long, PTR, *arguments)(table[index])


def check(status):
    if status < 0:
        raise OSError(f"Windows app catalog returned HRESULT 0x{status & 0xffffffff:08x}")


@contextmanager
def interface():
    obj = PTR()
    try:
        yield obj
    finally:
        if obj:
            method(obj, 2)(obj)  # IUnknown::Release


def item_name(item, kind, ole):
    text = PTR()
    try:
        status = method(item, 5, c.c_uint, c.POINTER(PTR))(item, kind, c.byref(text))
        return c.wstring_at(text) if status >= 0 and text else ""
    finally:
        if text:
            ole.CoTaskMemFree(text)


def installed_apps():
    ole = c.windll.ole32
    initialized = ole.CoInitializeEx(None, 2)
    if initialized != -2147417850:  # RPC_E_CHANGED_MODE means the caller already chose an apartment.
        check(initialized)
    try:
        with interface() as folder, interface() as iterator:
            check(c.windll.shell32.SHGetKnownFolderItem(APPS_FOLDER, 0, None, SHELL_ITEM, c.byref(folder)))
            bind = method(folder, 3, PTR, PTR, PTR, c.POINTER(PTR))
            check(bind(folder, None, ENUM_ITEMS, ENUM_SHELL_ITEMS, c.byref(iterator)))
            advance = method(iterator, 3, c.c_ulong, c.POINTER(PTR), c.POINTER(c.c_ulong))
            apps = []
            while True:
                with interface() as item:
                    count = c.c_ulong()
                    result = advance(iterator, 1, c.byref(item), c.byref(count))
                    check(result)
                    if not count.value:
                        break
                    name = item_name(item, 0, ole)  # SIGDN_NORMALDISPLAY
                    identity = item_name(item, 0x80018001, ole)  # SIGDN_PARENTRELATIVEPARSING
                    if name and identity:
                        apps.append((name, "startapp:" + identity))
            return apps
    finally:
        if initialized >= 0:
            ole.CoUninitialize()
