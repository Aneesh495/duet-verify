"""Profile keys live in a platform key store. The demo uses ephemeral memory."""

import sys

from .domain import Fault, require


class EphemeralKeys:
    def __init__(self):
        self.keys = {}

    def put(self, name, key):
        require(name not in self.keys, "duplicate_key")
        self.keys[name] = key

    def get(self, name):
        return self.keys.get(name)

    def delete(self, name):
        self.keys.pop(name, None)


class Keychain:
    def __init__(self):
        require(sys.platform == "darwin", "key_store_unavailable")
        import Security

        self.s = Security

    def _query(self, name):
        s = self.s
        return {
            s.kSecClass: s.kSecClassGenericPassword,
            s.kSecAttrService: "org.aneesh495.duet-verify.v1",
            s.kSecAttrAccount: name,
            s.kSecAttrSynchronizable: False,
        }

    def put(self, name, key):
        s = self.s
        status, _ = s.SecItemAdd({**self._query(name), s.kSecValueData: key}, None)
        require(status == s.errSecSuccess, "key_write_failed", str(status))

    def get(self, name):
        s = self.s
        status, data = s.SecItemCopyMatching({**self._query(name), s.kSecReturnData: True}, None)
        if status == s.errSecItemNotFound:
            return None
        require(status == s.errSecSuccess, "key_read_failed", str(status))
        return bytes(data)

    def delete(self, name):
        s = self.s
        status = s.SecItemDelete(self._query(name))
        require(status in (s.errSecSuccess, s.errSecItemNotFound), "key_delete_failed", str(status))


def platform_keys():
    if sys.platform == "darwin":
        return Keychain()
    raise Fault("key_store_unavailable")
