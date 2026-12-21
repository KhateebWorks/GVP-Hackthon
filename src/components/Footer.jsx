import { Logo } from './Logo'

export function Footer({ onNavigate }) {
  const year = new Date().getFullYear()

  return (
    <footer className="border-t border-[#E3E0D6] bg-[#F6F5F1]">
      <div className="mx-auto max-w-6xl px-6 py-12 lg:px-8">
        <div className="flex flex-col gap-8 md:flex-row md:items-center md:justify-between">
          <div className="max-w-sm">
            <button
              type="button"
              onClick={() => onNavigate('home')}
              className="cursor-pointer rounded-lg"
            >
              <Logo size="sm" />
            </button>
            <p className="mt-3 text-sm leading-relaxed text-[#53615B]">
              A simple, transparent platform for citizens to report local public
              issues and follow them through to resolution.
            </p>
          </div>

          <nav
            aria-label="Footer"
            className="flex flex-wrap items-center gap-x-8 gap-y-3 text-sm font-medium text-[#53615B]"
          >
            <button
              type="button"
              onClick={() => onNavigate('home')}
              className="cursor-pointer transition-colors hover:text-[#354B43]"
            >
              Home
            </button>
            <button
              type="button"
              onClick={() => onNavigate('submit')}
              className="cursor-pointer transition-colors hover:text-[#354B43]"
            >
              Submit Complaint
            </button>
            <button
              type="button"
              onClick={() => onNavigate('track')}
              className="cursor-pointer transition-colors hover:text-[#354B43]"
            >
              Track Complaint
            </button>
            <button
              type="button"
              onClick={() => onNavigate('about')}
              className="cursor-pointer transition-colors hover:text-[#354B43]"
            >
              About
            </button>
          </nav>
        </div>

        <div className="mt-10 flex flex-col gap-2 border-t border-[#E3E0D6] pt-6 text-xs text-[#76847E] sm:flex-row sm:items-center sm:justify-between">
          <p>© {year} CivicVoice Public Complaint Portal.</p>
          <p>Frontend prototype — submissions are stored locally in your browser.</p>
        </div>
      </div>
    </footer>
  )
}
