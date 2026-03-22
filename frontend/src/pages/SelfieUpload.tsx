import { useState } from "react"
import { Button } from "@/components/ui/button"

const SelfieUpload = () => {
  const [file, setFile] = useState<File | null>(null)

  const uploadSelfie = async () => {
    if (!file) return alert("Select selfie")

    const formData = new FormData()
    formData.append("file", file)

    const res = await fetch(
      "http://localhost:5000/api/upload-selfie",
      {
        method: "POST",
        headers: {
          Authorization: `Bearer ${localStorage.getItem("token")}`
        },
        body: formData
      }
    )

    const data = await res.json()
    alert(data.message)
  }

  return (
    <div className="space-y-3">
      <h2 className="font-semibold">Upload Selfie</h2>

      <input
        type="file"
        accept="image/*"
        onChange={(e)=>setFile(e.target.files?.[0] || null)}
      />

      <Button onClick={uploadSelfie}>
        Upload Selfie
      </Button>
    </div>
  )
}

export default SelfieUpload
