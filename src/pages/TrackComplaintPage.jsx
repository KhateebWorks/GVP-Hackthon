import { useState, useEffect } from 'react'
import {
  Search,
  ArrowLeft,
  Check,
  MapPin,
  Calendar,
  Building2,
  User,
  Tag,
  AlertCircle,
  ArrowRight,
  RotateCw,
} from 'lucide-react'
import {
  STATUS_STAGES,
  STAGE_DESCRIPTIONS,
  formatDate,
} from '../data/complaints'
import { StatusBadge } from '../components/StatusBadge'

export function TrackComplaintPage({
  complaints,
  initialQuery = '',
  onNavigate,
  onAdvanceStatus,
}) {
  const [query, setQuery] = useState(initialQuery)
  const [activeComplaintId, setActiveComplaintId] = useState(
    initialQuery || complaints[0]?.id || ''
  )
  const [searchError, setSearchError] = useState('')
  const [hasSearched, setHasSearched] = useState(Boolean(initialQuery))

  useEffect(() => {
    if (initialQuery) {
      setQuery(initialQuery)
      const match = complaints.find(
        (item) => item.id.toUpperCase() === initialQuery.trim().toUpperCase()
      )
      if (match) {
        setActiveComplaintId(match.id)
        setSearchError('')
        setHasSearched(true)
      } else {
        setActiveComplaintId('')
        setSearchError(`No complaint found with reference ID "${initialQuery}".`)
        setHasSearched(true)
      }
    }
  }, [initialQuery, complaints])

  const activeComplaint = complaints.find((c) => c.id === activeComplaintId) || null

  const handleSearch = (e) => {
    e.preventDefault()
    const cleaned = query.trim().toUpperCase()
    setHasSearched(true)

    if (!cleaned) {
      setSearchError('Please enter a complaint reference ID to search.')
      setActiveComplaintId('')
      return
    }

    const match = complaints.find((item) => item.id.toUpperCase() === cleaned)
    if (!match) {
      setSearchError(
        `No complaint found matching "${cleaned}". Check the ID or select one of the sample reports above.`
      )
      setActiveComplaintId('')
      return
    }

    setSearchError('')
    setActiveComplaintId(match.id)
  }

  const handleQuickSelect = (id) => {
    setQuery(id)
    setActiveComplaintId(id)
    setSearchError('')
    setHasSearched(true)
  }

  const currentStageIndex = activeComplaint
    ? STATUS_STAGES.indexOf(activeComplaint.status)
    : -1

  return (
    <main className="mx-auto max-w-6xl px-6 pb-24 pt-10 lg:px-8 lg:pt-14">
      <button
        type="button"
        onClick={() => onNavigate('home')}
        className="group mb-8 inline-flex cursor-pointer items-center gap-2 text-sm font-medium text-[#53615B] transition-colors hover:text-[#354B43]"
      >
        <ArrowLeft className="h-4 w-4 transition-transform group-hover:-translate-x-0.5" />
        Back to Home
      </button>

      <div className="max-w-2xl">
        <p className="text-xs font-semibold uppercase tracking-[0.14em] text-[#C76B50]">
          Live Status Lookup
        </p>
        <h1 className="mt-2 font-heading text-3xl font-bold tracking-[-0.025em] text-[#1E2925] sm:text-4xl">
          Track a complaint
        </h1>
        <p className="mt-3 text-base leading-relaxed text-[#53615B]">
          Enter your reference ID to view complaint details and follow its
          progress through each resolution stage.
        </p>
      </div>

      {/* Search Bar */}
      <div className="mt-10 rounded-3xl border border-[#E3E0D6] bg-white p-6 shadow-soft sm:p-8">
        <form onSubmit={handleSearch} className="flex flex-col gap-3 sm:flex-row">
          <div className="relative flex-1">
            <label htmlFor="complaintIdSearch" className="sr-only">
              Complaint Reference ID
            </label>
            <Search
              className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[#76847E]"
              aria-hidden="true"
            />
            <input
              id="complaintIdSearch"
              type="text"
              value={query}
              onChange={(e) => {
                setQuery(e.target.value)
                if (searchError) setSearchError('')
              }}
              placeholder="Enter Complaint ID (e.g. CV-2026-1042)"
              className="w-full rounded-xl border border-[#DDD9CE] bg-[#FAF9F6] py-3.5 pl-11 pr-4 text-sm font-medium text-[#1E2925] placeholder:font-normal placeholder:text-[#8E9A95] transition-all focus:border-[#354B43] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#354B43]/15"
            />
          </div>

          <button
            type="submit"
            className="inline-flex cursor-pointer items-center justify-center gap-2 rounded-xl bg-[#354B43] px-7 py-3.5 text-sm font-semibold text-[#F6F5F1] transition-colors hover:bg-[#293B34] sm:w-auto"
          >
            Search
          </button>
        </form>

        {/* Quick-try sample IDs */}
        <div className="mt-5 flex flex-wrap items-center gap-2">
          <span className="mr-1 text-xs font-medium text-[#76847E]">
            Try a sample ID:
          </span>
          {complaints.slice(0, 5).map((item) => {
            const isSelected = activeComplaintId === item.id
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => handleQuickSelect(item.id)}
                className={`cursor-pointer rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
                  isSelected
                    ? 'border-[#354B43] bg-[#354B43] text-[#F6F5F1]'
                    : 'border-[#E3E0D6] bg-[#FAF9F6] text-[#53615B] hover:border-[#354B43]/40 hover:text-[#1E2925]'
                }`}
              >
                {item.id}
              </button>
            )
          })}
        </div>

        {searchError && (
          <div
            role="alert"
            className="mt-5 flex items-start gap-3 rounded-xl border border-[#ECCFC6] bg-[#F8ECE8] px-4 py-3.5 text-sm text-[#8F432E]"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#C76B50]" />
            <span>{searchError}</span>
          </div>
        )}
      </div>

      {/* Results Area */}
      {activeComplaint ? (
        <div className="mt-8 grid gap-8 lg:grid-cols-12">
          {/* Complaint Details */}
          <section
            aria-label="Complaint information"
            className="rounded-3xl border border-[#E3E0D6] bg-white p-6 shadow-soft sm:p-8 lg:col-span-7"
          >
            <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#EFECE4] pb-6">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.12em] text-[#76847E]">
                  Reference ID
                </p>
                <p className="mt-1 font-heading text-xl font-bold text-[#1E2925]">
                  {activeComplaint.id}
                </p>
              </div>
              <StatusBadge status={activeComplaint.status} />
            </div>

            <div className="mt-6">
              <h2 className="font-heading text-2xl font-bold tracking-[-0.02em] text-[#1E2925]">
                {activeComplaint.title}
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-[#53615B] sm:text-[15px]">
                {activeComplaint.description}
              </p>
            </div>

            {activeComplaint.image && (
              <div className="mt-6">
                <p className="mb-2 text-xs font-medium uppercase tracking-wider text-[#76847E]">
                  Submitted Photo
                </p>
                <img
                  src={activeComplaint.image}
                  alt={`Attachment for complaint ${activeComplaint.id}`}
                  className="max-h-64 w-full rounded-2xl border border-[#E3E0D6] object-cover sm:w-auto"
                />
              </div>
            )}

            <dl className="mt-8 grid gap-5 border-t border-[#EFECE4] pt-6 sm:grid-cols-2">
              <div className="flex items-start gap-3">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#F3F1EB] text-[#354B43]">
                  <Tag className="h-4 w-4" />
                </div>
                <div>
                  <dt className="text-xs text-[#76847E]">Category</dt>
                  <dd className="mt-0.5 text-sm font-medium text-[#1E2925]">
                    {activeComplaint.category}
                  </dd>
                </div>
              </div>

              <div className="flex items-start gap-3">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#F3F1EB] text-[#354B43]">
                  <Building2 className="h-4 w-4" />
                </div>
                <div>
                  <dt className="text-xs text-[#76847E]">Assigned Department</dt>
                  <dd className="mt-0.5 text-sm font-medium text-[#1E2925]">
                    {activeComplaint.department}
                  </dd>
                </div>
              </div>

              <div className="flex items-start gap-3">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#F3F1EB] text-[#354B43]">
                  <MapPin className="h-4 w-4" />
                </div>
                <div>
                  <dt className="text-xs text-[#76847E]">Location</dt>
                  <dd className="mt-0.5 text-sm font-medium text-[#1E2925]">
                    {activeComplaint.location}
                  </dd>
                </div>
              </div>

              <div className="flex items-start gap-3">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#F3F1EB] text-[#354B43]">
                  <Calendar className="h-4 w-4" />
                </div>
                <div>
                  <dt className="text-xs text-[#76847E]">Date Submitted</dt>
                  <dd className="mt-0.5 text-sm font-medium text-[#1E2925]">
                    {formatDate(activeComplaint.createdAt)}
                  </dd>
                </div>
              </div>

              <div className="flex items-start gap-3 sm:col-span-2">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#F3F1EB] text-[#354B43]">
                  <User className="h-4 w-4" />
                </div>
                <div>
                  <dt className="text-xs text-[#76847E]">Reported By</dt>
                  <dd className="mt-0.5 text-sm font-medium text-[#1E2925]">
                    {activeComplaint.fullName}
                  </dd>
                </div>
              </div>
            </dl>
          </section>

          {/* Vertical Progress Timeline */}
          <aside
            aria-label="Complaint progress timeline"
            className="flex flex-col rounded-3xl border border-[#E3E0D6] bg-white p-6 shadow-soft sm:p-8 lg:col-span-5"
          >
            <div className="flex items-center justify-between border-b border-[#EFECE4] pb-5">
              <div>
                <h3 className="font-heading text-lg font-semibold text-[#1E2925]">
                  Progress Timeline
                </h3>
                <p className="mt-0.5 text-xs text-[#76847E]">
                  Last updated {formatDate(activeComplaint.updatedAt, true)}
                </p>
              </div>
              <span className="text-xs font-semibold text-[#354B43]">
                {currentStageIndex + 1} / {STATUS_STAGES.length}
              </span>
            </div>

            <ol className="mt-7 flex-1">
              {STATUS_STAGES.map((stage, index) => {
                const isCompleted = index < currentStageIndex
                const isCurrent = index === currentStageIndex
                const isUpcoming = index > currentStageIndex
                const updateEntry = activeComplaint.updates?.find(
                  (u) => u.stage === stage
                )
                const isLast = index === STATUS_STAGES.length - 1

                return (
                  <li key={stage} className="relative flex gap-4 pb-8 last:pb-0">
                    {/* Connecting line */}
                    {!isLast && (
                      <span
                        className={`absolute left-[15px] top-8 bottom-0 w-[2px] ${
                          index < currentStageIndex ? 'bg-[#354B43]' : 'bg-[#E3E0D6]'
                        }`}
                        aria-hidden="true"
                      />
                    )}

                    {/* Stage marker */}
                    <div className="relative z-10 flex h-8 w-8 shrink-0 items-center justify-center rounded-full">
                      {isCompleted || (isCurrent && stage === 'Resolved') ? (
                        <span className="flex h-8 w-8 items-center justify-center rounded-full bg-[#354B43] text-[#F6F5F1]">
                          <Check className="h-4 w-4" strokeWidth={2.5} />
                        </span>
                      ) : isCurrent ? (
                        <span className="flex h-8 w-8 items-center justify-center rounded-full border-2 border-[#C76B50] bg-[#F8ECE8]">
                          <span className="h-2.5 w-2.5 rounded-full bg-[#C76B50]" />
                        </span>
                      ) : (
                        <span className="flex h-8 w-8 items-center justify-center rounded-full border-2 border-[#DDD9CE] bg-white">
                          <span className="h-2 w-2 rounded-full bg-[#D0CCC0]" />
                        </span>
                      )}
                    </div>

                    {/* Stage content */}
                    <div className="flex-1 pt-0.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <h4
                          className={`font-heading text-sm font-semibold ${
                            isUpcoming ? 'text-[#8E9A95]' : 'text-[#1E2925]'
                          }`}
                        >
                          {stage}
                        </h4>
                        {isCurrent && stage !== 'Resolved' && (
                          <span className="rounded-full bg-[#F8ECE8] px-2.5 py-0.5 text-[11px] font-medium text-[#9E4E37]">
                            Current
                          </span>
                        )}
                      </div>

                      {updateEntry?.date && (
                        <p className="mt-1 text-xs text-[#76847E]">
                          {formatDate(updateEntry.date, true)}
                        </p>
                      )}

                      <p
                        className={`mt-1.5 text-xs leading-relaxed ${
                          isUpcoming ? 'text-[#9BA5A0]' : 'text-[#53615B]'
                        }`}
                      >
                        {updateEntry?.note || STAGE_DESCRIPTIONS[stage]}
                      </p>
                    </div>
                  </li>
                )
              })}
            </ol>

            {/* Subtle prototype action to simulate progress */}
            <div className="mt-8 border-t border-[#EFECE4] pt-5">
              {currentStageIndex < STATUS_STAGES.length - 1 ? (
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <span className="text-xs text-[#76847E]">
                    Prototype preview
                  </span>
                  <button
                    type="button"
                    onClick={() => onAdvanceStatus(activeComplaint.id)}
                    className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-[#DDD9CE] bg-[#FAF9F6] px-3 py-1.5 text-xs font-medium text-[#354B43] transition-colors hover:border-[#354B43] hover:bg-[#E6ECE9]"
                  >
                    <RotateCw className="h-3 w-3" />
                    Advance to {STATUS_STAGES[currentStageIndex + 1]}
                  </button>
                </div>
              ) : (
                <p className="text-xs font-medium text-[#354B43]">
                  This complaint has completed all resolution stages.
                </p>
              )}
            </div>
          </aside>
        </div>
      ) : (
        hasSearched && (
          <div className="mt-8 rounded-3xl border border-[#E3E0D6] bg-white p-10 text-center shadow-soft">
            <h2 className="font-heading text-xl font-semibold text-[#1E2925]">
              Need to file a new report?
            </h2>
            <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-[#53615B]">
              If your issue hasn&apos;t been logged yet, submit a new complaint
              and receive a tracking ID immediately.
            </p>
            <button
              type="button"
              onClick={() => onNavigate('submit')}
              className="mt-6 inline-flex cursor-pointer items-center gap-2 rounded-xl bg-[#C76B50] px-6 py-3 text-sm font-semibold text-white transition-colors hover:bg-[#B3593F]"
            >
              Report an Issue
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        )
      )}
    </main>
  )
}
