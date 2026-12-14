'use client'

import { useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { BookOpen } from 'lucide-react'

export default function LocalAccessPage() {
  const router = useRouter()

  useEffect(() => {
    router.replace('/')
  }, [router])

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex items-center justify-center px-4">
      <div className="max-w-md w-full bg-slate-900 border border-slate-800 rounded-xl p-8 text-center">
        <div className="flex justify-center mb-4">
          <BookOpen className="h-10 w-10 text-teal-400" />
        </div>
        <h1 className="text-xl font-semibold text-white mb-2">Qwen Book Studio</h1>
        <p className="text-sm text-slate-400 mb-6">
          100% local Qwen mode active — no external login or cloud OAuth required.
        </p>
        <button
          onClick={() => router.replace('/')}
          className="w-full bg-teal-500 hover:bg-teal-400 text-slate-950 font-semibold py-2.5 px-4 rounded-lg transition-colors"
        >
          Open Qwen Book Studio
        </button>
      </div>
    </div>
  )
}
