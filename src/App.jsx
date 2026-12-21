import { useState, useEffect, useCallback } from 'react'
import { Navbar } from './components/Navbar'
import { Footer } from './components/Footer'
import { LandingPage } from './pages/LandingPage'
import { SubmitComplaintPage } from './pages/SubmitComplaintPage'
import { TrackComplaintPage } from './pages/TrackComplaintPage'
import {
  STATUS_STAGES,
  generateComplaintId,
  getDepartmentForCategory,
  loadComplaints,
  saveComplaints,
} from './data/complaints'

const ADVANCE_NOTES = {
  'Under Review':
    'Municipal officer assigned to inspect the reported location and verify scope.',
  'In Progress':
    'Field maintenance team dispatched and active resolution work has started.',
  Resolved:
    'Work completed, verified on site, and issue marked as resolved.',
}

function getPageFromHash() {
  const hash = window.location.hash.replace('#', '').toLowerCase()
  if (hash === 'submit') return 'submit'
  if (hash === 'track') return 'track'
  if (hash === 'about') return 'about'
  return 'home'
}

export default function App() {
  const [activePage, setActivePage] = useState(getPageFromHash)
  const [complaints, setComplaints] = useState(loadComplaints)
  const [preselectedCategory, setPreselectedCategory] = useState('')
  const [trackQuery, setTrackQuery] = useState('')

  useEffect(() => {
    saveComplaints(complaints)
  }, [complaints])

  useEffect(() => {
    const onHashChange = () => {
      const next = getPageFromHash()
      setActivePage(next)
      if (next === 'about') {
        window.requestAnimationFrame(() => {
          document.getElementById('about')?.scrollIntoView({ behavior: 'smooth' })
        })
      }
    }
    window.addEventListener('hashchange', onHashChange)
    return () => window.removeEventListener('hashchange', onHashChange)
  }, [])

  const navigate = useCallback((page) => {
    if (page === 'about') {
      setActivePage('home')
      window.history.replaceState(null, '', '#about')
      window.requestAnimationFrame(() => {
        const el = document.getElementById('about')
        if (el) {
          el.scrollIntoView({ behavior: 'smooth', block: 'start' })
        }
      })
      return
    }

    setActivePage(page)
    if (page === 'home') {
      window.history.replaceState(null, '', '#home')
    } else {
      window.history.replaceState(null, '', `#${page}`)
    }
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }, [])

  const handleSelectCategory = useCallback(
    (category) => {
      setPreselectedCategory(category)
      navigate('submit')
    },
    [navigate]
  )

  const handleSubmitComplaint = useCallback(
    (payload) => {
      const now = new Date().toISOString()
      const newRecord = {
        id: generateComplaintId(complaints.map((c) => c.id)),
        fullName: payload.fullName,
        email: payload.email,
        category: payload.category,
        title: payload.title,
        description: payload.description,
        location: payload.location,
        image: payload.image || null,
        status: 'Submitted',
        createdAt: now,
        updatedAt: now,
        department: getDepartmentForCategory(payload.category),
        updates: [
          {
            stage: 'Submitted',
            date: now,
            note: 'Complaint received through the CivicVoice portal and queued for triage.',
          },
        ],
      }

      setComplaints((prev) => [newRecord, ...prev])
      setPreselectedCategory('')
      return newRecord
    },
    [complaints]
  )

  const handleTrackId = useCallback(
    (id) => {
      setTrackQuery(id)
      navigate('track')
    },
    [navigate]
  )

  const handleAdvanceStatus = useCallback((id) => {
    setComplaints((prev) =>
      prev.map((item) => {
        if (item.id !== id) return item
        const currentIndex = STATUS_STAGES.indexOf(item.status)
        if (currentIndex < 0 || currentIndex >= STATUS_STAGES.length - 1) {
          return item
        }
        const nextStage = STATUS_STAGES[currentIndex + 1]
        const now = new Date().toISOString()
        return {
          ...item,
          status: nextStage,
          updatedAt: now,
          updates: [
            ...(item.updates || []),
            {
              stage: nextStage,
              date: now,
              note: ADVANCE_NOTES[nextStage] || `Status updated to ${nextStage}.`,
            },
          ],
        }
      })
    )
  }, [])

  const stats = {
    total: complaints.length,
    resolved: complaints.filter((c) => c.status === 'Resolved').length,
  }

  return (
    <div className="flex min-h-screen flex-col bg-[#F6F5F1] text-[#1E2925]">
      <Navbar activePage={activePage} onNavigate={navigate} />

      <div className="flex-1">
        {(activePage === 'home' || activePage === 'about') && (
          <LandingPage
            onNavigate={navigate}
            onSelectCategory={handleSelectCategory}
            stats={stats}
          />
        )}

        {activePage === 'submit' && (
          <SubmitComplaintPage
            preselectedCategory={preselectedCategory}
            onSubmitComplaint={handleSubmitComplaint}
            onNavigate={navigate}
            onTrackId={handleTrackId}
          />
        )}

        {activePage === 'track' && (
          <TrackComplaintPage
            complaints={complaints}
            initialQuery={trackQuery}
            onNavigate={navigate}
            onAdvanceStatus={handleAdvanceStatus}
          />
        )}
      </div>

      <Footer onNavigate={navigate} />
    </div>
  )
}
