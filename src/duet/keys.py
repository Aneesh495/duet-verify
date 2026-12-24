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


class SecretService:
    def __init__(self):
        import secretstorage

        self.connection = secretstorage.dbus_init()
        self.collection = secretstorage.get_default_collection(self.connection)
        require(not self.collection.is_locked(), "key_store_locked")

    @staticmethod
    def attributes(name):
        return {"application": "org.aneesh495.duet-verify.v1", "account": name}

    def item(self, name):
        items = list(self.collection.search_items(self.attributes(name)))
        require(len(items) <= 1, "duplicate_key")
        return items[0] if items else None

    def put(self, name, key):
        require(self.item(name) is None, "duplicate_key")
        self.collection.create_item(
            "Duet Verify", self.attributes(name), key, content_type="application/octet-stream"
        )

    def get(self, name):
        item = self.item(name)
        return item.get_secret() if item else None

    def delete(self, name):
        item = self.item(name)
        if item:
            item.delete()


def platform_keys():
    if sys.platform == "darwin":
        return Keychain()
    if sys.platform == "linux":
        return SecretService()
    raise Fault("key_store_unavailable")
