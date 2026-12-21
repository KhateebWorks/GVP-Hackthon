import {
  ArrowRight,
  Construction,
  Droplets,
  Zap,
  ShieldCheck,
  FileText,
  ClipboardCheck,
  Route,
  ArrowUpRight,
  Clock,
  Eye,
  Users,
} from 'lucide-react'
import { CATEGORIES } from '../data/complaints'
import heroIllustration from '../assets/civic-hero-cropped.jpg'

const CATEGORY_ICONS = {
  'Road & Infrastructure': Construction,
  'Water & Sanitation': Droplets,
  Electricity: Zap,
  'Public Safety': ShieldCheck,
}

const STEPS = [
  {
    number: '01',
    title: 'Submit your complaint.',
    description:
      'Share the issue category, location, and a brief description. Attach a photo if it helps clarify the problem.',
    icon: FileText,
  },
  {
    number: '02',
    title: 'Authorities review the issue.',
    description:
      'Your report is routed to the right municipal department to verify details and assign a field team.',
    icon: ClipboardCheck,
  },
  {
    number: '03',
    title: 'Track the resolution.',
    description:
      'Use your reference ID anytime to check progress from submission through active work and completion.',
    icon: Route,
  },
]

const PILLARS = [
  {
    icon: Clock,
    title: 'Faster routing',
    description:
      'Structured reports reach the responsible municipal desk directly without repeated back-and-forth.',
  },
  {
    icon: Eye,
    title: 'Clear visibility',
    description:
      'Every complaint moves through four transparent stages so citizens always know where things stand.',
  },
  {
    icon: Users,
    title: 'Community focused',
    description:
      'Built to make everyday neighborhood maintenance simpler and more accountable for everyone.',
  },
]

export function LandingPage({ onNavigate, onSelectCategory, stats }) {
  return (
    <main>
      {/* Hero Section */}
      <section className="mx-auto max-w-6xl px-6 pb-20 pt-10 lg:px-8 lg:pb-28 lg:pt-16">
        <div className="grid items-center gap-12 lg:grid-cols-12 lg:gap-16">
          <div className="lg:col-span-6">
            <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-[#E3E0D6] bg-white px-3.5 py-1.5 text-xs font-medium text-[#354B43]">
              <span className="h-2 w-2 rounded-full bg-[#C76B50]" aria-hidden="true" />
              Public Complaint Portal
            </div>

            <h1 className="font-heading text-4xl font-bold leading-[1.08] tracking-[-0.03em] text-[#1E2925] sm:text-5xl lg:text-[54px]">
              Your Voice Can Make a Difference.
            </h1>

            <p className="mt-6 max-w-lg text-base leading-relaxed text-[#53615B] sm:text-lg">
              Report public issues, raise concerns, and help make your community
              a better place.
            </p>

            <div className="mt-10 flex flex-col gap-3 sm:flex-row sm:items-center">
              <button
                type="button"
                onClick={() => onNavigate('submit')}
                className="group inline-flex cursor-pointer items-center justify-center gap-2 rounded-xl bg-[#C76B50] px-6 py-3.5 text-sm font-semibold text-white shadow-soft transition-all duration-200 hover:bg-[#B3593F] hover:shadow-soft-hover"
              >
                Report an Issue
                <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-0.5" />
              </button>

              <button
                type="button"
                onClick={() => onNavigate('track')}
                className="inline-flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-[#354B43]/25 bg-transparent px-6 py-3.5 text-sm font-semibold text-[#354B43] transition-all duration-200 hover:border-[#354B43] hover:bg-[#354B43]/5"
              >
                Track Complaint
              </button>
            </div>

            {/* Subtle civic summary strip */}
            <div className="mt-12 grid grid-cols-3 gap-4 border-t border-[#E3E0D6] pt-6 sm:flex sm:flex-wrap sm:items-center sm:gap-x-8 sm:gap-y-4">
              <div>
                <p className="font-heading text-xl font-bold text-[#1E2925]">
                  {stats.total}
                </p>
                <p className="text-xs text-[#76847E]">Active sample reports</p>
              </div>
              <div className="hidden h-8 w-px bg-[#E3E0D6] sm:block" aria-hidden="true" />
              <div>
                <p className="font-heading text-xl font-bold text-[#1E2925]">
                  {stats.resolved}
                </p>
                <p className="text-xs text-[#76847E]">Resolved issues</p>
              </div>
              <div className="hidden h-8 w-px bg-[#E3E0D6] sm:block" aria-hidden="true" />
              <div>
                <p className="font-heading text-xl font-bold text-[#1E2925]">
                  4 stages
                </p>
                <p className="text-xs text-[#76847E]">Transparent tracking</p>
              </div>
            </div>
          </div>

          <div className="lg:col-span-6">
            <div className="relative overflow-hidden rounded-3xl border border-[#E3E0D6] bg-[#F3F2ED] p-3 shadow-soft sm:p-4">
              <div className="overflow-hidden rounded-2xl bg-[#F6F5F1]">
                <img
                  src={heroIllustration}
                  alt="Illustration of a clean neighborhood with townhouses, trees, a streetlamp, a civic water facility, and residents walking and cycling along a shared path"
                  className="h-auto w-full object-cover mix-blend-multiply"
                />
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Popular Complaint Categories */}
      <section
        aria-labelledby="categories-heading"
        className="border-t border-[#E3E0D6] bg-[#F6F5F1] py-20 lg:py-24"
      >
        <div className="mx-auto max-w-6xl px-6 lg:px-8">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
            <div className="max-w-xl">
              <p className="text-xs font-semibold uppercase tracking-[0.14em] text-[#C76B50]">
                Categories
              </p>
              <h2
                id="categories-heading"
                className="mt-2 font-heading text-3xl font-bold tracking-[-0.025em] text-[#1E2925] sm:text-4xl"
              >
                Popular complaint categories
              </h2>
              <p className="mt-3 text-base leading-relaxed text-[#53615B]">
                Choose a service area below to start a report directly with the
                right department.
              </p>
            </div>

            <button
              type="button"
              onClick={() => onNavigate('submit')}
              className="group inline-flex cursor-pointer items-center gap-1.5 text-sm font-semibold text-[#354B43] transition-colors hover:text-[#C76B50]"
            >
              View full form
              <ArrowUpRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
            </button>
          </div>

          <div className="mt-12 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {CATEGORIES.map((category) => {
              const Icon = CATEGORY_ICONS[category.id] || Construction
              return (
                <button
                  key={category.id}
                  type="button"
                  onClick={() => onSelectCategory(category.label)}
                  className="group flex h-full cursor-pointer flex-col rounded-2xl border border-[#E3E0D6] bg-white p-6 text-left shadow-soft transition-all duration-200 hover:-translate-y-0.5 hover:border-[#354B43]/30 hover:shadow-soft-hover"
                >
                  <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-[#E6ECE9] text-[#354B43] transition-colors duration-200 group-hover:bg-[#354B43] group-hover:text-[#F6F5F1]">
                    <Icon className="h-5 w-5" strokeWidth={1.8} />
                  </div>

                  <h3 className="mt-6 font-heading text-lg font-semibold text-[#1E2925]">
                    {category.label}
                  </h3>

                  <p className="mt-2 flex-1 text-sm leading-relaxed text-[#53615B]">
                    {category.shortDesc}
                  </p>

                  <div className="mt-6 flex items-center justify-between border-t border-[#F0EDE5] pt-4 text-xs font-medium text-[#76847E]">
                    <span>Avg. response {category.avgResponse}</span>
                    <ArrowRight className="h-3.5 w-3.5 text-[#C76B50] transition-transform duration-200 group-hover:translate-x-1" />
                  </div>
                </button>
              )
            })}
          </div>
        </div>
      </section>

      {/* How It Works — Secondary Forest Green Surface (30% band) */}
      <section
        aria-labelledby="how-it-works-heading"
        className="bg-[#354B43] py-20 text-[#F6F5F1] lg:py-24"
      >
        <div className="mx-auto max-w-6xl px-6 lg:px-8">
          <div className="max-w-xl">
            <p className="text-xs font-semibold uppercase tracking-[0.14em] text-[#E3A08C]">
              How It Works
            </p>
            <h2
              id="how-it-works-heading"
              className="mt-2 font-heading text-3xl font-bold tracking-[-0.025em] text-[#F6F5F1] sm:text-4xl"
            >
              Three simple steps from report to resolution.
            </h2>
            <p className="mt-4 text-base leading-relaxed text-[#D0DCD6]">
              No confusing forms or phone trees. Every submission gets a clear
              reference ID and visible progress updates.
            </p>
          </div>

          <div className="mt-14 grid gap-8 md:grid-cols-3 md:gap-10">
            {STEPS.map((step, idx) => {
              const Icon = step.icon
              return (
                <div
                  key={step.number}
                  className="relative flex flex-col border-t border-[#F6F5F1]/20 pt-8"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-heading text-sm font-semibold tracking-wider text-[#E3A08C]">
                      STEP {step.number}
                    </span>
                    <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#293B34] text-[#F6F5F1]">
                      <Icon className="h-5 w-5" strokeWidth={1.75} />
                    </div>
                  </div>

                  <h3 className="mt-6 font-heading text-xl font-semibold text-[#F6F5F1]">
                    {step.title}
                  </h3>

                  <p className="mt-3 text-sm leading-relaxed text-[#D0DCD6]">
                    {step.description}
                  </p>

                  {idx < STEPS.length - 1 && (
                    <span
                      className="mt-6 hidden h-px w-8 bg-[#C76B50] md:block"
                      aria-hidden="true"
                    />
                  )}
                </div>
              )
            })}
          </div>

          <div className="mt-14 flex flex-col gap-4 border-t border-[#F6F5F1]/15 pt-10 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-sm text-[#D0DCD6]">
              Already have a reference ID? Check its latest status instantly.
            </p>
            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                onClick={() => onNavigate('submit')}
                className="inline-flex cursor-pointer items-center justify-center gap-2 rounded-xl bg-[#C76B50] px-5 py-3 text-sm font-semibold text-white transition-colors duration-200 hover:bg-[#B3593F]"
              >
                Submit a Complaint
              </button>
              <button
                type="button"
                onClick={() => onNavigate('track')}
                className="inline-flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-[#F6F5F1]/30 px-5 py-3 text-sm font-semibold text-[#F6F5F1] transition-colors duration-200 hover:bg-[#F6F5F1]/10"
              >
                Track Status
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* About Section */}
      <section
        id="about"
        aria-labelledby="about-heading"
        className="bg-[#F6F5F1] py-20 lg:py-24"
      >
        <div className="mx-auto max-w-6xl px-6 lg:px-8">
          <div className="grid gap-12 lg:grid-cols-12 lg:gap-16">
            <div className="lg:col-span-5">
              <p className="text-xs font-semibold uppercase tracking-[0.14em] text-[#C76B50]">
                About CivicVoice
              </p>
              <h2
                id="about-heading"
                className="mt-2 font-heading text-3xl font-bold tracking-[-0.025em] text-[#1E2925] sm:text-4xl"
              >
                Built for calm, transparent civic communication.
              </h2>
              <p className="mt-4 text-base leading-relaxed text-[#53615B]">
                CivicVoice is a modern public grievance portal prototype designed
                to bridge the gap between residents and local services. Reporting
                a broken streetlight, leaking pipe, or unsafe crossing should
                feel straightforward and reassuring.
              </p>
            </div>

            <div className="grid gap-8 sm:grid-cols-3 lg:col-span-7">
              {PILLARS.map((pillar) => {
                const Icon = pillar.icon
                return (
                  <div key={pillar.title} className="flex flex-col">
                    <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-[#E3E0D6] bg-white text-[#354B43]">
                      <Icon className="h-4.5 w-4.5" strokeWidth={1.8} />
                    </div>
                    <h3 className="mt-5 font-heading text-base font-semibold text-[#1E2925]">
                      {pillar.title}
                    </h3>
                    <p className="mt-2 text-sm leading-relaxed text-[#53615B]">
                      {pillar.description}
                    </p>
                  </div>
                )
              })}
            </div>
          </div>
        </div>
      </section>
    </main>
  )
}
