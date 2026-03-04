import { useEffect, useState, useCallback } from 'react'
import { useParams, Link } from 'react-router-dom'
import CriteriaTree from '../components/CriteriaTree'

interface PolicyData {
  id: number
  title: string
  pdf_url: string
  source_page_url: string
  discovered_at: string | null
  download: {
    stored_location: string
    downloaded_at: string | null
    http_status: number
    error: string | null
  } | null
  structured: {
    structured_json: {
      title: string
      insurance_name: string
      rules: any
    }
    structured_at: string | null
    llm_metadata: any
    validation_error: string | null
  } | null
}

export default function PolicyDetail() {
  const { id } = useParams<{ id: string }>()
  const [policy, setPolicy] = useState<PolicyData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [structuring, setStructuring] = useState(false)
  const [structureError, setStructureError] = useState<string | null>(null)

  const fetchPolicy = useCallback(() => {
    fetch(`/api/policies/${id}`)
      .then(r => {
        if (!r.ok) throw new Error('Policy not found')
        return r.json()
      })
      .then(data => { setPolicy(data); setLoading(false) })
      .catch(e => { setError(e.message); setLoading(false) })
  }, [id])

  useEffect(() => { fetchPolicy() }, [fetchPolicy])

  const handleStructure = () => {
    setStructuring(true)
    setStructureError(null)
    fetch(`/api/policies/${id}/structure`, { method: 'POST' })
      .then(r => {
        if (!r.ok) return r.json().then(d => { throw new Error(d.detail || 'Structuring failed') })
        return r.json()
      })
      .then(() => {
        setStructuring(false)
        fetchPolicy()
      })
      .catch(e => {
        setStructuring(false)
        setStructureError(e.message)
      })
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600" />
      </div>
    )
  }

  if (error || !policy) {
    return (
      <div className="text-center py-20">
        <p className="text-red-600 mb-4">{error || 'Policy not found'}</p>
        <Link to="/" className="text-blue-600 hover:underline">Back to list</Link>
      </div>
    )
  }

  const canStructure = policy.download && !policy.download.error

  return (
    <div>
      <Link to="/" className="inline-flex items-center gap-1 text-sm text-gray-500 hover:text-blue-600 mb-4 transition-colors">
        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
        </svg>
        Back to all policies
      </Link>

      <div className="mb-6">
        <h1 className="text-2xl font-bold text-gray-900 mb-2">{policy.title}</h1>
        <div className="flex flex-wrap gap-3">
          <a
            href={policy.pdf_url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-blue-50 text-blue-700 rounded-lg text-sm font-medium hover:bg-blue-100 transition-colors"
          >
            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
            </svg>
            View PDF
          </a>
          <a
            href={policy.source_page_url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-gray-50 text-gray-600 rounded-lg text-sm font-medium hover:bg-gray-100 transition-colors"
          >
            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
            </svg>
            Source Page
          </a>
          {canStructure && (
            <button
              onClick={handleStructure}
              disabled={structuring}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-purple-50 text-purple-700 rounded-lg text-sm font-medium hover:bg-purple-100 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {structuring ? (
                <>
                  <div className="w-4 h-4 animate-spin rounded-full border-2 border-purple-300 border-t-purple-700" />
                  Structuring...
                </>
              ) : (
                <>
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                  </svg>
                  {policy.structured ? 'Re-structure' : 'Structure'}
                </>
              )}
            </button>
          )}
        </div>
      </div>

      {structureError && (
        <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">
          <span className="font-medium">Structuring error:</span> {structureError}
        </div>
      )}

      {policy.download && (
        <div className="mb-6 p-3 bg-gray-50 rounded-lg text-sm text-gray-600">
          <span className="font-medium">Download:</span>{' '}
          {policy.download.error ? (
            <span className="text-red-600">Failed &mdash; {policy.download.error}</span>
          ) : (
            <span className="text-green-600">
              OK (HTTP {policy.download.http_status}) &middot; {policy.download.stored_location}
            </span>
          )}
        </div>
      )}

      {policy.structured ? (
        <div>
          <div className="flex items-center gap-3 mb-4">
            <h2 className="text-lg font-semibold text-gray-900">
              {policy.structured.structured_json.title}
            </h2>
            <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-green-100 text-green-700">
              Structured
            </span>
          </div>

          {policy.structured.validation_error && (
            <div className="mb-4 p-3 bg-yellow-50 border border-yellow-200 rounded-lg text-sm text-yellow-800">
              <span className="font-medium">Validation warning:</span> {policy.structured.validation_error}
            </div>
          )}

          <div className="mb-3 text-xs text-gray-400">
            Model: {policy.structured.llm_metadata?.model} &middot;
            Structured: {policy.structured.structured_at ? new Date(policy.structured.structured_at).toLocaleString() : 'N/A'}
          </div>

          <CriteriaTree rules={policy.structured.structured_json.rules} />
        </div>
      ) : (
        <div className="text-center py-12 bg-white rounded-lg border border-gray-200">
          <svg className="w-12 h-12 mx-auto text-gray-300 mb-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
          </svg>
          <p className="text-gray-500 text-sm mb-4">This policy has not been structured yet.</p>
          {canStructure && (
            <button
              onClick={handleStructure}
              disabled={structuring}
              className="inline-flex items-center gap-1.5 px-4 py-2 bg-purple-600 text-white rounded-lg text-sm font-medium hover:bg-purple-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {structuring ? (
                <>
                  <div className="w-4 h-4 animate-spin rounded-full border-2 border-purple-300 border-t-white" />
                  Structuring...
                </>
              ) : (
                <>
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
                  </svg>
                  Structure this policy
                </>
              )}
            </button>
          )}
        </div>
      )}
    </div>
  )
}
