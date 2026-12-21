import { useState, useEffect } from 'react'
import { Menu, X } from 'lucide-react'
import { Logo } from './Logo'

const NAV_ITEMS = [
  { id: 'home', label: 'Home' },
  { id: 'submit', label: 'Submit Complaint' },
  { id: 'track', label: 'Track Complaint' },
  { id: 'about', label: 'About' },
]

export function Navbar({ activePage, onNavigate }) {
  const [mobileOpen, setMobileOpen] = useState(false)
  const [scrolled, setScrolled] = useState(false)

  useEffect(() => {
    const handleScroll = () => setScrolled(window.scrollY > 12)
    window.addEventListener('scroll', handleScroll, { passive: true })
    return () => window.removeEventListener('scroll', handleScroll)
  }, [])

  const handleLinkClick = (id) => {
    setMobileOpen(false)
    onNavigate(id)
  }

  return (
    <header
      className={`sticky top-0 z-40 w-full transition-all duration-200 ${
        scrolled
          ? 'bg-[#F6F5F1]/95 backdrop-blur-md border-b border-[#E3E0D6]'
          : 'bg-[#F6F5F1] border-b border-transparent'
      }`}
    >
      <div className="mx-auto flex h-[72px] max-w-6xl items-center justify-between px-6 lg:px-8">
        <button
          type="button"
          onClick={() => handleLinkClick('home')}
          className="cursor-pointer rounded-lg focus-visible:outline-offset-4"
          aria-label="CivicVoice home"
        >
          <Logo />
        </button>

        {/* Desktop navigation */}
        <nav aria-label="Primary" className="hidden md:flex items-center gap-1">
          {NAV_ITEMS.map((item) => {
            const isActive =
              activePage === item.id || (item.id === 'home' && activePage === 'home')
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => handleLinkClick(item.id)}
                className={`relative cursor-pointer rounded-lg px-4 py-2 text-sm font-medium transition-colors duration-200 ${
                  isActive
                    ? 'text-[#354B43]'
                    : 'text-[#53615B] hover:text-[#1E2925] hover:bg-[#EFEDE7]'
                }`}
              >
                {item.label}
                {isActive && item.id !== 'about' && (
                  <span
                    className="absolute bottom-1 left-4 right-4 h-[2px] rounded-full bg-[#C76B50]"
                    aria-hidden="true"
                  />
                )}
              </button>
            )
          })}
        </nav>

        {/* Mobile menu toggle */}
        <button
          type="button"
          onClick={() => setMobileOpen((prev) => !prev)}
          className="inline-flex h-10 w-10 cursor-pointer items-center justify-center rounded-lg border border-[#E3E0D6] bg-white text-[#1E2925] transition-colors hover:bg-[#EFEDE7] md:hidden"
          aria-label={mobileOpen ? 'Close navigation menu' : 'Open navigation menu'}
          aria-expanded={mobileOpen}
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      {/* Mobile navigation drawer */}
      {mobileOpen && (
        <nav
          aria-label="Mobile"
          className="border-t border-[#E3E0D6] bg-[#F6F5F1] px-6 pb-6 pt-3 md:hidden"
        >
          <div className="flex flex-col gap-1">
            {NAV_ITEMS.map((item) => {
              const isActive = activePage === item.id
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => handleLinkClick(item.id)}
                  className={`flex cursor-pointer items-center justify-between rounded-xl px-4 py-3 text-left text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-[#354B43] text-[#F6F5F1]'
                      : 'text-[#1E2925] hover:bg-[#EFEDE7]'
                  }`}
                >
                  <span>{item.label}</span>
                  {isActive && (
                    <span className="h-1.5 w-1.5 rounded-full bg-[#C76B50]" aria-hidden="true" />
                  )}
                </button>
              )
            })}
          </div>
        </nav>
      )}
    </header>
  )
}
