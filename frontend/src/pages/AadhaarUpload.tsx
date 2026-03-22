import { useState } from "react"
import { Button } from "@/components/ui/button"

const AadhaarUpload = () => {

  const [file,setFile] = useState<File | null>(null)

  const uploadAadhaar = async () => {

    if(!file) return alert("Select Aadhaar")

    const formData = new FormData()
    formData.append("file",file)

    const res = await fetch(
      "http://localhost:5000/api/upload-document/aadhaar",
      {
        method:"POST",
        headers:{
          Authorization:`Bearer ${localStorage.getItem("token")}`
        },
        body:formData
      }
    )

    const data = await res.json()

    alert(
      `AI Score: ${data.ai_score}\nVerification: ${data.verification}`
    )
  }

  return (
    <div className="space-y-3">

      <h2 className="font-semibold">Upload Aadhaar</h2>

      <input
        type="file"
        accept="image/*,application/pdf"
        onChange={(e)=>setFile(e.target.files?.[0] || null)}
      />

      <Button onClick={uploadAadhaar}>
        Upload Aadhaar
      </Button>

    </div>
  )
}

export default AadhaarUpload
