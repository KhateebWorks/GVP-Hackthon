import { useState, useEffect, useRef } from 'react'
import {
  ArrowLeft,
  ArrowRight,
  Upload,
  X,
  CheckCircle2,
  AlertCircle,
  Copy,
  Check,
  Shield,
  Clock,
  MapPin,
} from 'lucide-react'
import { FORM_CATEGORIES, formatDate } from '../data/complaints'

const MAX_IMAGE_BYTES = 5 * 1024 * 1024
const ACCEPTED_TYPES = ['image/jpeg', 'image/png', 'image/webp', 'image/gif']

const INITIAL_FORM = {
  fullName: '',
  email: '',
  category: '',
  title: '',
  description: '',
  location: '',
}

function validateForm(values) {
  const errors = {}

  if (!values.fullName.trim()) {
    errors.fullName = 'Please enter your full name.'
  } else if (values.fullName.trim().length < 2) {
    errors.fullName = 'Name should be at least 2 characters.'
  }

  if (!values.email.trim()) {
    errors.email = 'Please enter your email address.'
  } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(values.email.trim())) {
    errors.email = 'Please enter a valid email address.'
  }

  if (!values.category) {
    errors.category = 'Please choose a complaint category.'
  }

  if (!values.title.trim()) {
    errors.title = 'Please enter a short complaint title.'
  } else if (values.title.trim().length < 5) {
    errors.title = 'Title should be at least 5 characters.'
  }

  if (!values.description.trim()) {
    errors.description = 'Please describe the issue in detail.'
  } else if (values.description.trim().length < 20) {
    errors.description = 'Please provide at least 20 characters describing the issue.'
  }

  if (!values.location.trim()) {
    errors.location = 'Please provide the street, landmark, or area.'
  }

  return errors
}

export function SubmitComplaintPage({
  preselectedCategory = '',
  onSubmitComplaint,
  onNavigate,
  onTrackId,
}) {
  const [form, setForm] = useState({
    ...INITIAL_FORM,
    category: preselectedCategory || '',
  })
  const [imageData, setImageData] = useState(null)
  const [imageName, setImageName] = useState('')
  const [imageError, setImageError] = useState('')
  const [isDragging, setIsDragging] = useState(false)
  const [errors, setErrors] = useState({})
  const [submitError, setSubmitError] = useState('')
  const [submittedRecord, setSubmittedRecord] = useState(null)
  const [copied, setCopied] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const fileInputRef = useRef(null)

  useEffect(() => {
    if (preselectedCategory) {
      setForm((prev) => ({ ...prev, category: preselectedCategory }))
      setErrors((prev) => ({ ...prev, category: undefined }))
    }
  }, [preselectedCategory])

  const updateField = (field, value) => {
    setForm((prev) => ({ ...prev, [field]: value }))
    if (errors[field]) {
      setErrors((prev) => ({ ...prev, [field]: undefined }))
    }
    if (submitError) setSubmitError('')
  }

  const processImageFile = (file) => {
    setImageError('')
    if (!file) return

    if (!ACCEPTED_TYPES.includes(file.type)) {
      setImageError('Please upload a JPG, PNG, WebP, or GIF image.')
      return
    }

    if (file.size > MAX_IMAGE_BYTES) {
      setImageError('Image must be smaller than 5 MB.')
      return
    }

    const reader = new FileReader()
    reader.onload = () => {
      setImageData(reader.result)
      setImageName(file.name)
    }
    reader.onerror = () => {
      setImageError('Could not read the selected image. Please try another file.')
    }
    reader.readAsDataURL(file)
  }

  const handleFileChange = (e) => {
    const file = e.target.files?.[0]
    processImageFile(file)
  }

  const handleDrop = (e) => {
    e.preventDefault()
    setIsDragging(false)
    const file = e.dataTransfer.files?.[0]
    processImageFile(file)
  }

  const handleRemoveImage = () => {
    setImageData(null)
    setImageName('')
    setImageError('')
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }
  }

  const handleSubmit = (e) => {
    e.preventDefault()
    const validationErrors = validateForm(form)
    if (Object.keys(validationErrors).length > 0) {
      setErrors(validationErrors)
      setSubmitError('Please review and fix the highlighted fields below.')
      return
    }

    setSubmitError('')
    setIsSubmitting(true)

    // Subtle simulated submission delay for realistic feedback
    window.setTimeout(() => {
      const record = onSubmitComplaint({
        fullName: form.fullName.trim(),
        email: form.email.trim(),
        category: form.category,
        title: form.title.trim(),
        description: form.description.trim(),
        location: form.location.trim(),
        image: imageData,
      })

      setSubmittedRecord(record)
      setIsSubmitting(false)
      window.scrollTo({ top: 0, behavior: 'smooth' })
    }, 350)
  }

  const handleCopyId = async () => {
    if (!submittedRecord) return
    try {
      await navigator.clipboard.writeText(submittedRecord.id)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 2000)
    } catch {
      setCopied(false)
    }
  }

  const handleReset = () => {
    setSubmittedRecord(null)
    setForm(INITIAL_FORM)
    handleRemoveImage()
    setErrors({})
    setSubmitError('')
    setCopied(false)
  }

  const inputBaseClass = (hasError) =>
    `w-full rounded-xl border bg-white px-4 py-3 text-sm text-[#1E2925] placeholder:text-[#8E9A95] transition-all duration-200 focus:outline-none focus:ring-2 ${
      hasError
        ? 'border-[#C76B50] focus:border-[#C76B50] focus:ring-[#C76B50]/20'
        : 'border-[#DDD9CE] hover:border-[#C6C1B4] focus:border-[#354B43] focus:ring-[#354B43]/15'
    }`

  if (submittedRecord) {
    return (
      <main className="mx-auto max-w-3xl px-6 pb-24 pt-12 lg:px-8 lg:pt-16">
        <div className="rounded-3xl border border-[#E3E0D6] bg-white p-8 shadow-soft sm:p-12">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-[#E6ECE9] text-[#354B43]">
            <CheckCircle2 className="h-7 w-7" strokeWidth={2} />
          </div>

          <h1 className="mt-6 font-heading text-3xl font-bold tracking-[-0.025em] text-[#1E2925]">
            Complaint submitted successfully.
          </h1>

          <p className="mt-3 max-w-xl text-base leading-relaxed text-[#53615B]">
            Thank you, {submittedRecord.fullName}. Your report has been recorded
            and routed to the{' '}
            <span className="font-medium text-[#1E2925]">
              {submittedRecord.department}
            </span>
            . Save your reference ID to track progress anytime.
          </p>

          {/* Reference ID box */}
          <div className="mt-8 flex flex-col gap-4 rounded-2xl bg-[#354B43] p-6 text-[#F6F5F1] sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="text-xs font-medium uppercase tracking-[0.12em] text-[#BFD0C7]">
                Reference ID
              </p>
              <p className="mt-1 font-heading text-2xl font-bold tracking-wide sm:text-3xl">
                {submittedRecord.id}
              </p>
            </div>

            <button
              type="button"
              onClick={handleCopyId}
              className="inline-flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-[#F6F5F1]/25 bg-[#293B34] px-4 py-2.5 text-sm font-medium text-[#F6F5F1] transition-colors hover:bg-[#1E2D27]"
            >
              {copied ? (
                <>
                  <Check className="h-4 w-4 text-[#A8C4B6]" />
                  Copied
                </>
              ) : (
                <>
                  <Copy className="h-4 w-4" />
                  Copy ID
                </>
              )}
            </button>
          </div>

          {/* Summary details */}
          <div className="mt-8 divide-y divide-[#EFECE4] rounded-2xl border border-[#E3E0D6] bg-[#FAF9F6] px-6">
            <div className="flex flex-col gap-1 py-4 sm:flex-row sm:justify-between">
              <span className="text-xs font-medium uppercase tracking-wider text-[#76847E]">
                Issue
              </span>
              <span className="text-sm font-medium text-[#1E2925] sm:text-right">
                {submittedRecord.title}
              </span>
            </div>
            <div className="flex flex-col gap-1 py-4 sm:flex-row sm:justify-between">
              <span className="text-xs font-medium uppercase tracking-wider text-[#76847E]">
                Category
              </span>
              <span className="text-sm text-[#1E2925]">{submittedRecord.category}</span>
            </div>
            <div className="flex flex-col gap-1 py-4 sm:flex-row sm:justify-between">
              <span className="text-xs font-medium uppercase tracking-wider text-[#76847E]">
                Location
              </span>
              <span className="text-sm text-[#1E2925]">{submittedRecord.location}</span>
            </div>
            <div className="flex flex-col gap-1 py-4 sm:flex-row sm:justify-between">
              <span className="text-xs font-medium uppercase tracking-wider text-[#76847E]">
                Submitted on
              </span>
              <span className="text-sm text-[#1E2925]">
                {formatDate(submittedRecord.createdAt, true)}
              </span>
            </div>
          </div>

          {submittedRecord.image && (
            <div className="mt-6">
              <p className="mb-2 text-xs font-medium uppercase tracking-wider text-[#76847E]">
                Attached Image
              </p>
              <img
                src={submittedRecord.image}
                alt="Submitted issue attachment"
                className="max-h-56 rounded-2xl border border-[#E3E0D6] object-cover"
              />
            </div>
          )}

          <div className="mt-10 flex flex-col gap-3 sm:flex-row">
            <button
              type="button"
              onClick={() => onTrackId(submittedRecord.id)}
              className="group inline-flex cursor-pointer items-center justify-center gap-2 rounded-xl bg-[#C76B50] px-6 py-3.5 text-sm font-semibold text-white transition-all hover:bg-[#B3593F]"
            >
              Track This Complaint
              <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
            </button>
            <button
              type="button"
              onClick={handleReset}
              className="inline-flex cursor-pointer items-center justify-center rounded-xl border border-[#DDD9CE] bg-white px-6 py-3.5 text-sm font-semibold text-[#354B43] transition-colors hover:bg-[#EFEDE7]"
            >
              Submit Another
            </button>
          </div>
        </div>
      </main>
    )
  }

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
          Report an Issue
        </p>
        <h1 className="mt-2 font-heading text-3xl font-bold tracking-[-0.025em] text-[#1E2925] sm:text-4xl">
          Submit a complaint
        </h1>
        <p className="mt-3 text-base leading-relaxed text-[#53615B]">
          Provide clear details about the issue so the relevant department can
          locate and address it promptly.
        </p>
      </div>

      <div className="mt-10 grid gap-10 lg:grid-cols-12 lg:gap-12">
        {/* Form Card */}
        <form
          onSubmit={handleSubmit}
          noValidate
          className="rounded-3xl border border-[#E3E0D6] bg-white p-6 shadow-soft sm:p-10 lg:col-span-8"
        >
          {submitError && (
            <div
              role="alert"
              className="mb-6 flex items-start gap-3 rounded-xl border border-[#ECCFC6] bg-[#F8ECE8] px-4 py-3.5 text-sm text-[#8F432E]"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#C76B50]" />
              <span>{submitError}</span>
            </div>
          )}

          <div className="grid gap-6 sm:grid-cols-2">
            {/* Full Name */}
            <div>
              <label
                htmlFor="fullName"
                className="mb-2 block text-sm font-medium text-[#1E2925]"
              >
                Full Name <span className="text-[#C76B50]">*</span>
              </label>
              <input
                id="fullName"
                type="text"
                autoComplete="name"
                placeholder="e.g. Jordan Patel"
                value={form.fullName}
                onChange={(e) => updateField('fullName', e.target.value)}
                className={inputBaseClass(Boolean(errors.fullName))}
                aria-invalid={Boolean(errors.fullName)}
              />
              {errors.fullName && (
                <p className="mt-1.5 text-xs text-[#B3593F]">{errors.fullName}</p>
              )}
            </div>

            {/* Email Address */}
            <div>
              <label
                htmlFor="email"
                className="mb-2 block text-sm font-medium text-[#1E2925]"
              >
                Email Address <span className="text-[#C76B50]">*</span>
              </label>
              <input
                id="email"
                type="email"
                autoComplete="email"
                placeholder="jordan@example.com"
                value={form.email}
                onChange={(e) => updateField('email', e.target.value)}
                className={inputBaseClass(Boolean(errors.email))}
                aria-invalid={Boolean(errors.email)}
              />
              {errors.email && (
                <p className="mt-1.5 text-xs text-[#B3593F]">{errors.email}</p>
              )}
            </div>
          </div>

          <div className="mt-6 grid gap-6 sm:grid-cols-2">
            {/* Complaint Category */}
            <div>
              <label
                htmlFor="category"
                className="mb-2 block text-sm font-medium text-[#1E2925]"
              >
                Complaint Category <span className="text-[#C76B50]">*</span>
              </label>
              <select
                id="category"
                value={form.category}
                onChange={(e) => updateField('category', e.target.value)}
                className={`${inputBaseClass(Boolean(errors.category))} cursor-pointer`}
                aria-invalid={Boolean(errors.category)}
              >
                <option value="">Select a category</option>
                {FORM_CATEGORIES.map((category) => (
                  <option key={category} value={category}>
                    {category}
                  </option>
                ))}
              </select>
              {errors.category && (
                <p className="mt-1.5 text-xs text-[#B3593F]">{errors.category}</p>
              )}
            </div>

            {/* Location */}
            <div>
              <label
                htmlFor="location"
                className="mb-2 block text-sm font-medium text-[#1E2925]"
              >
                Location <span className="text-[#C76B50]">*</span>
              </label>
              <input
                id="location"
                type="text"
                placeholder="Street, ward, or nearest landmark"
                value={form.location}
                onChange={(e) => updateField('location', e.target.value)}
                className={inputBaseClass(Boolean(errors.location))}
                aria-invalid={Boolean(errors.location)}
              />
              {errors.location && (
                <p className="mt-1.5 text-xs text-[#B3593F]">{errors.location}</p>
              )}
            </div>
          </div>

          {/* Complaint Title */}
          <div className="mt-6">
            <label
              htmlFor="title"
              className="mb-2 block text-sm font-medium text-[#1E2925]"
            >
              Complaint Title <span className="text-[#C76B50]">*</span>
            </label>
            <input
              id="title"
              type="text"
              placeholder="Brief summary, e.g. Broken streetlight outside library"
              value={form.title}
              onChange={(e) => updateField('title', e.target.value)}
              className={inputBaseClass(Boolean(errors.title))}
              aria-invalid={Boolean(errors.title)}
            />
            {errors.title && (
              <p className="mt-1.5 text-xs text-[#B3593F]">{errors.title}</p>
            )}
          </div>

          {/* Complaint Description */}
          <div className="mt-6">
            <div className="mb-2 flex items-center justify-between">
              <label
                htmlFor="description"
                className="block text-sm font-medium text-[#1E2925]"
              >
                Complaint Description <span className="text-[#C76B50]">*</span>
              </label>
              <span className="text-xs text-[#76847E]">
                {form.description.length} chars
              </span>
            </div>
            <textarea
              id="description"
              rows={5}
              placeholder="Describe what happened, how long it has been an issue, and any safety concerns..."
              value={form.description}
              onChange={(e) => updateField('description', e.target.value)}
              className={`${inputBaseClass(Boolean(errors.description))} resize-y leading-relaxed`}
              aria-invalid={Boolean(errors.description)}
            />
            {errors.description && (
              <p className="mt-1.5 text-xs text-[#B3593F]">{errors.description}</p>
            )}
          </div>

          {/* Optional Image Upload */}
          <div className="mt-6">
            <label
              htmlFor="imageUpload"
              className="mb-2 block text-sm font-medium text-[#1E2925]"
            >
              Upload an Image{' '}
              <span className="font-normal text-[#76847E]">(optional)</span>
            </label>

            {!imageData ? (
              <div
                onDragOver={(e) => {
                  e.preventDefault()
                  setIsDragging(true)
                }}
                onDragLeave={() => setIsDragging(false)}
                onDrop={handleDrop}
                onClick={() => fileInputRef.current?.click()}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault()
                    fileInputRef.current?.click()
                  }
                }}
                className={`flex cursor-pointer flex-col items-center justify-center rounded-2xl border border-dashed px-6 py-8 text-center transition-colors ${
                  isDragging
                    ? 'border-[#C76B50] bg-[#F8ECE8]/50'
                    : 'border-[#CBC6B8] bg-[#FAF9F6] hover:border-[#354B43] hover:bg-[#F3F1EB]'
                }`}
              >
                <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-white text-[#354B43] shadow-sm">
                  <Upload className="h-5 w-5" />
                </div>
                <p className="mt-3 text-sm font-medium text-[#1E2925]">
                  Click to upload or drag and drop
                </p>
                <p className="mt-1 text-xs text-[#76847E]">
                  JPG, PNG, WebP, or GIF up to 5 MB
                </p>
              </div>
            ) : (
              <div className="relative overflow-hidden rounded-2xl border border-[#E3E0D6] bg-[#FAF9F6] p-3">
                <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
                  <img
                    src={imageData}
                    alt="Preview of uploaded complaint image"
                    className="h-28 w-full rounded-xl object-cover sm:w-36"
                  />
                  <div className="flex-1 min-w-0">
                    <p className="truncate text-sm font-medium text-[#1E2925]">
                      {imageName}
                    </p>
                    <p className="mt-1 text-xs text-[#53615B]">
                      Ready to attach with your report.
                    </p>
                    <button
                      type="button"
                      onClick={handleRemoveImage}
                      className="mt-3 inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-[#DDD9CE] bg-white px-3 py-1.5 text-xs font-medium text-[#53615B] transition-colors hover:border-[#C76B50] hover:text-[#B3593F]"
                    >
                      <X className="h-3.5 w-3.5" />
                      Remove image
                    </button>
                  </div>
                </div>
              </div>
            )}

            <input
              ref={fileInputRef}
              id="imageUpload"
              type="file"
              accept="image/*"
              onChange={handleFileChange}
              className="sr-only"
            />
            {imageError && (
              <p className="mt-2 text-xs text-[#B3593F]">{imageError}</p>
            )}
          </div>

          {/* Submit button */}
          <div className="mt-8 flex flex-col gap-4 border-t border-[#EFECE4] pt-6 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-xs text-[#76847E]">
              Fields marked with <span className="text-[#C76B50]">*</span> are
              required.
            </p>
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex w-full cursor-pointer items-center justify-center gap-2 rounded-xl bg-[#C76B50] px-8 py-3.5 text-sm font-semibold text-white shadow-soft transition-all duration-200 hover:bg-[#B3593F] hover:shadow-soft-hover disabled:cursor-not-allowed disabled:opacity-70 sm:w-auto"
            >
              {isSubmitting ? 'Submitting...' : 'Submit Complaint'}
            </button>
          </div>
        </form>

        {/* Forest green guidance sidebar */}
        <aside className="lg:col-span-4">
          <div className="sticky top-24 rounded-3xl bg-[#354B43] p-8 text-[#F6F5F1] shadow-soft">
            <h2 className="font-heading text-xl font-semibold">
              What happens after you submit?
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-[#D0DCD6]">
              Every report receives a unique reference ID so you can check on
              updates without needing an account.
            </p>

            <ul className="mt-8 space-y-6">
              <li className="flex gap-3.5">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#293B34] text-[#E3A08C]">
                  <MapPin className="h-4 w-4" />
                </div>
                <div>
                  <h3 className="text-sm font-semibold text-[#F6F5F1]">
                    Be specific with location
                  </h3>
                  <p className="mt-1 text-xs leading-relaxed text-[#C6D4CD]">
                    Mention cross streets, house numbers, or nearby landmarks for
                    faster inspection.
                  </p>
                </div>
              </li>

              <li className="flex gap-3.5">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#293B34] text-[#E3A08C]">
                  <Clock className="h-4 w-4" />
                </div>
                <div>
                  <h3 className="text-sm font-semibold text-[#F6F5F1]">
                    Typical review window
                  </h3>
                  <p className="mt-1 text-xs leading-relaxed text-[#C6D4CD]">
                    Most submissions move from Submitted to Under Review within
                    24 to 48 hours.
                  </p>
                </div>
              </li>

              <li className="flex gap-3.5">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#293B34] text-[#E3A08C]">
                  <Shield className="h-4 w-4" />
                </div>
                <div>
                  <h3 className="text-sm font-semibold text-[#F6F5F1]">
                    Local prototype storage
                  </h3>
                  <p className="mt-1 text-xs leading-relaxed text-[#C6D4CD]">
                    In this demo, your complaint is saved safely in your
                    browser&apos;s local storage so you can track it right away.
                  </p>
                </div>
              </li>
            </ul>
          </div>
        </aside>
      </div>
    </main>
  )
}
