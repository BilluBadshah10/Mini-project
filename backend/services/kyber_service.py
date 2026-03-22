import oqs

class KyberService:
    @staticmethod
    def generate_keys():
        kem = oqs.KeyEncapsulation("ML-KEM-512")
        public_key = kem.generate_keypair()
        private_key = kem.export_secret_key()
        return public_key, private_key

    @staticmethod
    def encrypt_key(public_key):
        kem = oqs.KeyEncapsulation("ML-KEM-512")
        ciphertext, shared_secret = kem.encap_secret(public_key)
        return ciphertext, shared_secret

    @staticmethod
    def decrypt_key(private_key, ciphertext):
        kem = oqs.KeyEncapsulation("ML-KEM-512")
        kem.import_secret_key(private_key)
        shared_secret = kem.decap_secret(ciphertext)
        return shared_secret
