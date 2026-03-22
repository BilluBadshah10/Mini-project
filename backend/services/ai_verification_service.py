import pytesseract
import cv2
import re
import numpy as np
import pdfplumber
from pdf2image import convert_from_path
from pyzbar.pyzbar import decode
from deepface import DeepFace


class AIVerificationService:

    # ================= OCR EXTRACTION =================
    @staticmethod
    def extract_text(file_path):
        try:
            if file_path.lower().endswith(".pdf"):
                with pdfplumber.open(file_path) as pdf:
                    text = ""
                    for page in pdf.pages:
                        text += page.extract_text() or ""

                if text.strip():
                    return text

                pages = convert_from_path(file_path, dpi=300)
                image = np.array(pages[0])
            else:
                image = cv2.imread(file_path)

            if image is None:
                return ""

            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            gray = cv2.medianBlur(gray, 3)

            return pytesseract.image_to_string(gray)

        except Exception as e:
            print("AI OCR Error:", str(e))
            return ""

    # ================= QR DETECTION =================
    @staticmethod
    def detect_qr(file_path):
        try:
            image = cv2.imread(file_path)
            if image is None:
                return False

            codes = decode(image)
            return len(codes) > 0

        except Exception as e:
            print("QR detection error:", e)
            return False

    # ================= UIDAI LAYOUT =================
    @staticmethod
    def detect_uidai_layout(file_path):
        try:
            image = cv2.imread(file_path)
            if image is None:
                return False

            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            edges = cv2.Canny(gray, 50, 150)

            edge_density = edges.mean()

            if edge_density > 5:
                return True

            return False

        except Exception as e:
            print("Layout detection error:", e)
            return False

    # ================= FACE MATCH =================
    @staticmethod
    def verify_face(aadhaar_image, selfie_image):
        try:
            result = DeepFace.verify(
                img1_path=aadhaar_image,
                img2_path=selfie_image,
                model_name="Facenet"
            )

            return result["verified"]

        except Exception as e:
            print("Face verification error:", e)
            return False

    # ================= FACE CROP =================
    @staticmethod
    def crop_face(image_path):

        image = cv2.imread(image_path)

        face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        faces = face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.3,
            minNeighbors=5
        )

        if len(faces) == 0:
            return None

        x, y, w, h = faces[0]

        face = image[y:y+h, x:x+w]

        crop_path = image_path.replace(".png", "_face.png")

        cv2.imwrite(crop_path, face)

        return crop_path

    # ================= AADHAAR =================
    @staticmethod
    def verify_aadhaar(file_path, text, db_name, db_aadhaar):

        score = 0

        full_match = re.search(r"\b\d{4}\s?\d{4}\s?\d{4}\b", text)
        masked_match = re.search(r"X{4}\W?X{4}\W?(\d{4})", text)

        if full_match:
            extracted = full_match.group().replace(" ", "")
            if extracted == db_aadhaar:
                score += 50

        elif masked_match:
            last4 = masked_match.group(1)
            if last4 == db_aadhaar[-4:]:
                score += 30

        if db_name.lower() in text.lower():
            score += 20

        if AIVerificationService.detect_qr(file_path):
            score += 20

        if AIVerificationService.detect_uidai_layout(file_path):
            score += 10

        return {
            "document_type": "aadhaar",
            "confidence_score": score,
            "status": "auto_verified" if score >= 80 else "manual_review"
        }

    # ================= PAN =================
    @staticmethod
    def verify_pan(text, db_name):

        score = 0

        pan_match = re.search(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", text)

        if pan_match:
            score += 60

        if db_name.lower() in text.lower():
            score += 40

        return {
            "document_type": "pan",
            "confidence_score": score,
            "status": "auto_verified" if score >= 75 else "manual_review"
        }

    # ================= DRIVING LICENSE =================
    @staticmethod
    def verify_driving_license(text, db_name):

        score = 0

        dl_match = re.search(r"\b[A-Z]{2}\d{2}\s?\d{11}\b", text)

        if dl_match:
            score += 60

        if db_name.lower() in text.lower():
            score += 40

        return {
            "document_type": "driving_license",
            "confidence_score": score,
            "status": "auto_verified" if score >= 75 else "manual_review"
        }

    # ================= PASSPORT =================
    @staticmethod
    def verify_passport(text, db_name):

        score = 0

        passport_match = re.search(r"\b[A-Z][0-9]{7}\b", text)

        if passport_match:
            score += 60

        if db_name.lower() in text.lower():
            score += 40

        return {
            "document_type": "passport",
            "confidence_score": score,
            "status": "auto_verified" if score >= 75 else "manual_review"
        }

    # ================= VOTER =================
    @staticmethod
    def verify_voter(text, db_name):

        score = 0

        voter_match = re.search(r"\b[A-Z]{3}[0-9]{7}\b", text)

        if voter_match:
            score += 60

        if db_name.lower() in text.lower():
            score += 40

        return {
            "document_type": "voter_id",
            "confidence_score": score,
            "status": "auto_verified" if score >= 75 else "manual_review"
        }

    # ================= MAIN ROUTER =================
    @staticmethod
    def verify_document(file_path, doc_type, user):

        text = AIVerificationService.extract_text(file_path)

        print("========= EXTRACTED TEXT =========")
        print(text)
        print("==================================")

        if not text.strip():
            return {
                "document_type": doc_type,
                "confidence_score": 0,
                "status": "manual_review"
            }

        if doc_type == "aadhaar":
            return AIVerificationService.verify_aadhaar(
                file_path,
                text,
                user["full_name"],
                user["aadhaar"]
            )

        elif doc_type == "pan":
            return AIVerificationService.verify_pan(
                text,
                user["full_name"]
            )

        elif doc_type == "driving":
            return AIVerificationService.verify_driving_license(
                text,
                user["full_name"]
            )

        elif doc_type == "passport":
            return AIVerificationService.verify_passport(
                text,
                user["full_name"]
            )

        elif doc_type == "voter":
            return AIVerificationService.verify_voter(
                text,
                user["full_name"]
            )

        return None
