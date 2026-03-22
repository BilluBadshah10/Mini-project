from flask import Blueprint, jsonify, request, send_file, current_app
from models.user_model import get_user_by_id
from database.db import get_db
from werkzeug.utils import secure_filename
from bson import ObjectId
from utils.auth_middleware import token_required, role_required

from services.pqc_service import PQCService
from services.ai_verification_service import AIVerificationService
from services.aes_service import AESService
from services.kyber_service import KyberService
from services.dilithium_service import DilithiumService

import io
import uuid
import os

biometric_bp = Blueprint("biometric_bp", __name__)

ALLOWED_DOC_TYPES = ["aadhaar", "pan", "passport", "driving", "voter"]

# ================= ADMIN =================

@biometric_bp.route("/admin/user/<user_id>", methods=["GET"])
@role_required("admin")
def get_single_user(current_user, user_id):
    db = get_db()
    user = db.users.find_one({"_id": ObjectId(user_id)}, {"password": 0})

    if not user:
        return jsonify({"message": "User not found"}), 404

    user["_id"] = str(user["_id"])
    return jsonify(user)


@biometric_bp.route("/all-users", methods=["GET"])
@role_required("admin")
def get_all_users(current_user):
    db = get_db()
    users = list(db.users.find({}, {"password": 0}))

    for user in users:
        user["_id"] = str(user["_id"])

    return jsonify(users)


# ================= VIEW DOCUMENT (USER) =================

@biometric_bp.route("/view-document/<doc_type>", methods=["GET"])
@token_required
def view_document(current_user, doc_type):

    user = get_user_by_id(current_user["user_id"])
    if not user:
        return jsonify({"message": "User not found"}), 404

    document = user.get("documents", {}).get(doc_type)
    if not document:
        return jsonify({"message": "Document not found"}), 404

    file_path = document.get("path")
    if not file_path or not os.path.exists(file_path):
        return jsonify({"message": "File not found"}), 404

    # 🔥 HANDLE NON-PQC FILE (IMPORTANT)
    pqc = document.get("pqc")
    if not pqc:
        return send_file(
            file_path,
            mimetype="application/pdf",
            as_attachment=False
        )

    # 🔐 READ ENCRYPTED FILE
    with open(file_path, "rb") as f:
        encrypted_data = f.read()

    try:
        kyber_priv = bytes.fromhex(pqc["kyber_private_key"])
        ciphertext = bytes.fromhex(pqc["kyber_ciphertext"])

        shared_secret = KyberService.decrypt_key(kyber_priv, ciphertext)
        aes_key = shared_secret[:32]

        decrypted_data = AESService.decrypt(encrypted_data, aes_key)

        return send_file(
            io.BytesIO(decrypted_data),
            mimetype="application/pdf",
            as_attachment=False
        )

    except Exception as e:
        print("VIEW ERROR:", str(e))
        return jsonify({"error": str(e)}), 500

# ================= VERIFY INTEGRITY =================

@biometric_bp.route("/verify-integrity/<doc_type>", methods=["GET"])
@token_required
def verify_integrity(current_user, doc_type):

    if doc_type not in ALLOWED_DOC_TYPES:
        return jsonify({"message": "Invalid document type"}), 400

    user = get_user_by_id(current_user["user_id"])
    if not user:
        return jsonify({"message": "User not found"}), 404

    document = user.get("documents", {}).get(doc_type)
    if not document or not document.get("uploaded"):
        return jsonify({"message": "Document not uploaded"}), 404

    file_path = document.get("path")
    if not os.path.exists(file_path):
        return jsonify({"message": "File not found"}), 404

    with open(file_path, "rb") as f:
        encrypted_data = f.read()

    pqc = document.get("pqc")

    # 🔥 IMPORTANT: handle non-encrypted docs
    if not pqc:
        return jsonify({
            "quantum_security": False,
            "signature_valid": False,
            "integrity_valid": False
        }), 200

    try:
        # Integrity
        stored_marker = pqc.get("pqc_marker")
        current_marker = PQCService.create_pqc_marker(encrypted_data)
        if isinstance(current_marker, bytes):
            current_marker = current_marker.hex()

        integrity_valid = (stored_marker == current_marker)

        # Signature
        signature_valid = False
        if pqc.get("signature") and pqc.get("dilithium_public_key"):
            signature = bytes.fromhex(pqc["signature"])
            public_key = bytes.fromhex(pqc["dilithium_public_key"])

            signature_valid = DilithiumService.verify_signature(
                public_key,
                encrypted_data,
                signature
            )

        return jsonify({
            "quantum_security": True,
            "signature_valid": signature_valid,
            "integrity_valid": integrity_valid
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ================= VIEW DOCUMENT (ADMIN) =================

@biometric_bp.route("/admin/view-document/<user_id>/<doc_type>", methods=["GET"])
@role_required("admin")
def admin_view_document(current_user, user_id, doc_type):
    user = get_user_by_id(user_id)
    document = user.get("documents", {}).get(doc_type)

    if not document:
        return jsonify({"message": "Document not found"}), 404

    file_path = document.get("path")

    if not file_path or not os.path.exists(file_path):
        return jsonify({"message": "File not found"}), 404

    with open(file_path, "rb") as f:
        encrypted_data = f.read()

    pqc = document.get("pqc", {})

    if not pqc.get("kyber_private_key") or not pqc.get("kyber_ciphertext"):
        return jsonify({"message": "Encryption data missing"}), 400

    try:
        kyber_priv = bytes.fromhex(pqc.get("kyber_private_key"))
        ciphertext = bytes.fromhex(pqc.get("kyber_ciphertext"))

        shared_secret = KyberService.decrypt_key(kyber_priv, ciphertext)
        aes_key = shared_secret[:32]

        decrypted_data = AESService.decrypt(encrypted_data, aes_key)

        return send_file(
            io.BytesIO(decrypted_data),
            mimetype="application/octet-stream",  # 🔥 FIXED
            as_attachment=False
        )

    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ================= VERIFY =================

@biometric_bp.route("/verify-document/<doc_type>", methods=["POST"])
@role_required("admin")
def verify_document(current_user, doc_type):

    # ✅ Validate doc type
    if doc_type not in ALLOWED_DOC_TYPES:
        return jsonify({"message": "Invalid document type"}), 400

    user_id = request.json.get("user_id")

    # ✅ Validate user_id
    if not user_id:
        return jsonify({"message": "User ID required"}), 400

    db = get_db()

    try:
        user = db.users.find_one({"_id": ObjectId(user_id)})

        # ✅ Check user exists
        if not user:
            return jsonify({"message": "User not found"}), 404

        document = user.get("documents", {}).get(doc_type)

        # ✅ Check document exists
        if not document or not document.get("uploaded"):
            return jsonify({"message": f"{doc_type} not uploaded"}), 400

        # ✅ Update status
        db.users.update_one(
            {"_id": ObjectId(user_id)},
            {
                "$set": {
                    f"documents.{doc_type}.verified": True,
                    f"documents.{doc_type}.rejected": False
                }
            }
        )

        return jsonify({
            "message": f"{doc_type} verified successfully",
            "status": "verified"
        }), 200

    except Exception as e:
        return jsonify({
            "message": "Verification failed",
            "error": str(e)
        }), 500


# ================= REJECT =================

@biometric_bp.route("/reject-document/<doc_type>", methods=["POST"])
@role_required("admin")
def reject_document(current_user, doc_type):
    user_id = request.json.get("user_id")

    db = get_db()
    db.users.update_one(
        {"_id": ObjectId(user_id)},
        {
            "$set": {
                f"documents.{doc_type}.verified": False,
                f"documents.{doc_type}.rejected": True
            }
        }
    )

    return jsonify({"message": "Rejected"}), 200


# ================= BIOMETRIC STATUS =================

@biometric_bp.route("/biometric-status", methods=["GET"])
@token_required
def biometric_status(current_user):
    user = get_user_by_id(current_user["user_id"])

    if not user:
        return jsonify({"message": "User not found"}), 404

    return jsonify({
        "biometric_status": "secured",
        "documents": user.get("documents", {})
    })


# ================= UPLOAD DOCUMENT =================

@biometric_bp.route("/upload-document/<doc_type>", methods=["POST"])
@token_required
def upload_document(current_user, doc_type):

    user = get_user_by_id(current_user["user_id"])
    if not user:
        return jsonify({"message": "User not found"}), 404

    file = request.files.get("file")
    if not file:
        return jsonify({"message": "File required"}), 400

    filename = secure_filename(file.filename)
    filepath = os.path.join(
        current_app.config["UPLOAD_FOLDER"],
        f"{uuid.uuid4()}_{filename}"
    )

    file.save(filepath)

    # READ FILE
    with open(filepath, "rb") as f:
        data = f.read()

    # KYBER
    kyber_pub, kyber_priv = KyberService.generate_keys()
    ciphertext, shared_secret = KyberService.encrypt_key(kyber_pub)
    aes_key = shared_secret[:32]

    # AES ENCRYPT
    encrypted_data = AESService.encrypt(data, aes_key)
    with open(filepath, "wb") as f:
        f.write(encrypted_data)

    # SIGN
    dilithium_pub, dilithium_priv = DilithiumService.generate_keys()
    signature = DilithiumService.sign_document(dilithium_priv, encrypted_data)

    # MARKER
    pqc_marker = PQCService.create_pqc_marker(encrypted_data)
    if isinstance(pqc_marker, bytes):
        pqc_marker = pqc_marker.hex()

    # SAVE DB
    db = get_db()
    db.users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                f"documents.{doc_type}.uploaded": True,
                f"documents.{doc_type}.path": filepath,
                f"documents.{doc_type}.pqc": {
                    "algorithm": "Kyber + Dilithium",
                    "kyber_private_key": kyber_priv.hex(),
                    "kyber_ciphertext": ciphertext.hex(),
                    "dilithium_public_key": dilithium_pub.hex(),
                    "signature": signature.hex(),
                    "pqc_marker": pqc_marker
                }
            }
        }
    )

    return jsonify({"message": "Uploaded successfully"}), 200
