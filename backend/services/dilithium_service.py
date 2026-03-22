import oqs

ALGO = "ML-DSA-44"

class DilithiumService:

    @staticmethod
    def generate_keys():
        sig = oqs.Signature(ALGO)
        public_key = sig.generate_keypair()
        private_key = sig.export_secret_key()
        return public_key, private_key

    @staticmethod
    def sign_document(private_key, data):
        sig = oqs.Signature(ALGO, secret_key=private_key)  # ✅ FIX
        return sig.sign(data)

    @staticmethod
    def verify_signature(public_key, data, signature):
        sig = oqs.Signature(ALGO)
        try:
            return sig.verify(data, signature, public_key)
        except:
            return False
