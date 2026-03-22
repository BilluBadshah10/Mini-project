import React, { useEffect, useState } from "react"
import {
  Shield,
  Clock,
  AlertCircle,
  CheckCircle2
} from "lucide-react"

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { jwtDecode } from "jwt-decode"
import SelfieUpload from "./SelfieUpload"

/* ---------------- TYPES ---------------- */

type DocumentType = {
  uploaded?: boolean
  verified?: boolean
  rejected?: boolean
  path?: string | null
}

type DocumentsMap = Record<string, DocumentType>

type DecodedToken = {
  user_id: string
  role: string
}

/* ---------------- STATUS CONFIG ---------------- */

const statusConfig = {
  verified: {
    label: "Verified",
    icon: CheckCircle2,
    color: "bg-green-500 text-white"
  },
  pending: {
    label: "Pending",
    icon: Clock,
    color: "bg-yellow-400 text-black"
  },
  not_submitted: {
    label: "Not Submitted",
    icon: AlertCircle,
    color: "bg-muted text-muted-foreground"
  }
} as const

const labelMap: Record<string, string> = {
  aadhaar: "Aadhaar Card",
  pan: "PAN Card",
  passport: "Passport",
  driving: "Driving License"
}

/* ---------------- COMPONENT ---------------- */

const Dashboard = () => {
  const [biometricStatus, setBiometricStatus] = useState("Loading...")
  const [documents, setDocuments] = useState<DocumentsMap>({})
  const [loading, setLoading] = useState(true)
  const [pqcStatus, setPqcStatus] = useState<any>({})

  /* -------- PQC FETCH -------- */

  const fetchPQCStatus = async (docType: string) => {
    try {
      const res = await fetch(
        `http://localhost:5000/api/verify-integrity/${docType}`,
        {
          headers: {
            Authorization: `Bearer ${localStorage.getItem("token")}`
          }
        }
      )
      const data = await res.json()

      setPqcStatus((prev: any) => ({
        ...prev,
        [docType]: data
      }))
    } catch (err) {
      console.error("PQC error", err)
    }
  }

  /* -------- FETCH STATUS -------- */

  const fetchStatus = async () => {
    try {
      const response = await fetch(
        "http://localhost:5000/api/biometric-status",
        {
          headers: {
            Authorization: `Bearer ${localStorage.getItem("token")}`
          }
        }
      )

      const data = await response.json()

      if (response.ok) {
        setBiometricStatus(data.biometric_status)
        setDocuments(data.documents || {})

        Object.keys(data.documents || {}).forEach((docType) => {
          fetchPQCStatus(docType)
        })
      } else {
        localStorage.removeItem("token")
        window.location.href = "/login"
      }
    } catch (error) {
      console.error(error)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchStatus()
  }, [])

  /* -------- VIEW -------- */

  const handleView = async (docType: string) => {
    const response = await fetch(
      `http://localhost:5000/api/view-document/${docType}`,
      {
        headers: {
          Authorization: `Bearer ${localStorage.getItem("token")}`
        }
      }
    )

    if (!response.ok) {
      alert("Failed to load document")
      return
    }

    const blob = await response.blob()
    const url = window.URL.createObjectURL(blob)
    window.open(url, "_blank")
  }

  /* -------- UPLOAD -------- */

  const handleUpload = (docType: string) => {
    const input = document.createElement("input")
    input.type = "file"

    input.onchange = async (e: any) => {
      const file = e.target.files[0]
      if (!file) return

      const formData = new FormData()
      formData.append("file", file)

      await fetch(
        `http://localhost:5000/api/upload-document/${docType}`,
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${localStorage.getItem("token")}`
          },
          body: formData
        }
      )

      fetchStatus()
    }

    input.click()
  }

  /* -------- LOADING -------- */

  if (loading) {
    return (
      <div className="flex justify-center items-center h-screen">
        <p className="text-muted-foreground">Loading Dashboard...</p>
      </div>
    )
  }

  /* -------- UI -------- */

  return (
    <div className="container mx-auto px-4 py-8 space-y-8">

      <h1 className="text-3xl font-bold">
        BharatID Secure Dashboard
      </h1>

      {/* STATUS */}
      <Card>
        <CardContent className="flex items-center gap-4 p-5">
          <Shield className="h-6 w-6 text-green-500" />
          <div>
            <p className="text-sm text-muted-foreground">
              Verification Status
            </p>
            <p className="text-lg font-bold text-green-600">
              {biometricStatus}
            </p>
          </div>
        </CardContent>
      </Card>

      {/* SELFIE */}
      <Card>
        <CardHeader>
          <CardTitle>AI Identity Verification</CardTitle>
        </CardHeader>
        <CardContent>
          <SelfieUpload />
        </CardContent>
      </Card>

      {/* DOCUMENTS */}
      <Card>
        <CardHeader>
          <CardTitle>Submitted Documents</CardTitle>
        </CardHeader>

        <CardContent className="space-y-4">

          {Object.entries(documents).map(([key, doc]) => {

            const uploaded = doc.uploaded || !!doc.path
            const verified = doc.verified || false
            const rejected = doc.rejected || false

            let status: keyof typeof statusConfig = "not_submitted"
            if (verified) status = "verified"
            else if (uploaded) status = "pending"

            const cfg = statusConfig[status]
            const pqc = pqcStatus[key]

            return (
              <div key={key} className="border rounded-lg p-4">

                {/* HEADER */}
                <div className="flex justify-between items-center mb-2">

                  <div>
                    <p className="font-semibold">
                      {labelMap[key] || key}
                    </p>

                    <Badge className={`mt-1 ${cfg.color}`}>
                      <cfg.icon className="h-3 w-3 mr-1" />
                      {cfg.label}
                    </Badge>
                  </div>

                  <div className="flex gap-2">
                    {!uploaded && (
                      <Button size="sm" onClick={() => handleUpload(key)}>
                        Upload
                      </Button>
                    )}

                    {uploaded && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => handleView(key)}
                      >
                        View
                      </Button>
                    )}

                    {uploaded && rejected && !verified && (
                      <Button
                        size="sm"
                        className="bg-orange-500 text-white"
                        onClick={() => handleUpload(key)}
                      >
                        Reupload
                      </Button>
                    )}
                  </div>

                </div>

                {/* 🔐 SECURITY PANEL */}
                {uploaded && pqc && (
                  <div className="text-xs bg-gray-50 p-3 rounded border space-y-1">

                    <div>
                      🔐 Quantum Security: {pqc.quantum_security ? "✅ Enabled" : "❌ Disabled"}
                    </div>

                    <div>
                      ✍ Signature: {pqc.signature_valid ? "✅ Valid" : "❌ Invalid"}
                    </div>

                    <div>
                      🛡 Integrity: {pqc.integrity_valid ? "✅ Safe" : "❌ Tampered"}
                    </div>

                  </div>
                )}

              </div>
            )
          })}

        </CardContent>
      </Card>

    </div>
  )
}

export default Dashboard
