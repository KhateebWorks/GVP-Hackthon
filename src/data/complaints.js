export const STORAGE_KEY = 'civicvoice_complaints_v1'

export const STATUS_STAGES = [
  'Submitted',
  'Under Review',
  'In Progress',
  'Resolved',
]

export const STAGE_DESCRIPTIONS = {
  Submitted: 'Your report has been logged and assigned a reference ID.',
  'Under Review': 'Municipal officers are verifying the issue and location details.',
  'In Progress': 'A field team has been dispatched and work is actively underway.',
  Resolved: 'The issue has been addressed and closed by the department.',
}

export const CATEGORIES = [
  {
    id: 'Road & Infrastructure',
    label: 'Road & Infrastructure',
    shortDesc: 'Potholes, damaged sidewalks, broken signage, and drainage grates.',
    department: 'Department of Public Works',
    avgResponse: '24–48 hrs',
  },
  {
    id: 'Water & Sanitation',
    label: 'Water & Sanitation',
    shortDesc: 'Pipe leaks, low water pressure, blocked drains, and waste collection.',
    department: 'Water & Sanitation Authority',
    avgResponse: '12–36 hrs',
  },
  {
    id: 'Electricity',
    label: 'Electricity',
    shortDesc: 'Streetlight outages, exposed wiring, and neighborhood power faults.',
    department: 'Municipal Power Services',
    avgResponse: '6–24 hrs',
  },
  {
    id: 'Public Safety',
    label: 'Public Safety',
    shortDesc: 'Unsafe crossings, obstructed sightlines, and dimly lit public areas.',
    department: 'Civic Safety Office',
    avgResponse: '4–18 hrs',
  },
]

export const FORM_CATEGORIES = [
  ...CATEGORIES.map((c) => c.label),
  'Parks & Environment',
  'Other Municipal Issue',
]

export const SAMPLE_COMPLAINTS = [
  {
    id: 'CV-2026-1042',
    fullName: 'Ananya Sharma',
    email: 'ananya.sharma@example.com',
    category: 'Road & Infrastructure',
    title: 'Deep pothole near Maple Street bus stop',
    description:
      'A large pothole has formed in the left lane directly beside the Maple Street bus shelter. Rainwater collects inside it daily, making it difficult for cyclists and commuters boarding the bus to see the depth.',
    location: 'Maple Street & 4th Avenue, Ward 7',
    image: null,
    status: 'In Progress',
    createdAt: '2026-12-16T09:15:00.000Z',
    updatedAt: '2026-12-20T14:30:00.000Z',
    department: 'Department of Public Works',
    updates: [
      {
        stage: 'Submitted',
        date: '2026-12-16T09:15:00.000Z',
        note: 'Complaint received through the CivicVoice portal with ward details.',
      },
      {
        stage: 'Under Review',
        date: '2026-12-17T11:40:00.000Z',
        note: 'Assigned to Ward 7 road inspection team. Site verified during morning patrol.',
      },
      {
        stage: 'In Progress',
        date: '2026-12-20T14:30:00.000Z',
        note: 'Repair crew scheduled with cold-mix asphalt patching. Cones placed for safety.',
      },
    ],
  },
  {
    id: 'CV-2026-1089',
    fullName: 'David Chen',
    email: 'david.chen@example.com',
    category: 'Water & Sanitation',
    title: 'Persistent water main seepage on Cedar Lane',
    description:
      'Clean water has been steadily leaking from a roadside valve chamber outside house numbers 18–22 on Cedar Lane since yesterday morning. The runoff is pooling along the curb and lowering tap pressure.',
    location: '18–22 Cedar Lane, North District',
    image: null,
    status: 'Under Review',
    createdAt: '2026-12-19T16:20:00.000Z',
    updatedAt: '2026-12-21T08:50:00.000Z',
    department: 'Water & Sanitation Authority',
    updates: [
      {
        stage: 'Submitted',
        date: '2026-12-19T16:20:00.000Z',
        note: 'Logged under urgent water leakage triage.',
      },
      {
        stage: 'Under Review',
        date: '2026-12-21T08:50:00.000Z',
        note: 'Valve blueprint pulled; engineer assigned to inspect pressure line this afternoon.',
      },
    ],
  },
  {
    id: 'CV-2026-0975',
    fullName: 'Priya Nair',
    email: 'priya.nair@example.com',
    category: 'Electricity',
    title: 'Three streetlights out along Oakwood Park path',
    description:
      'Three consecutive LED lampposts along the western pedestrian walkway of Oakwood Park have stopped turning on after dusk, leaving the shortcut to the community library completely dark.',
    location: 'West Walkway, Oakwood Park, Ward 3',
    image: null,
    status: 'Resolved',
    createdAt: '2026-12-10T18:45:00.000Z',
    updatedAt: '2026-12-15T17:10:00.000Z',
    department: 'Municipal Power Services',
    updates: [
      {
        stage: 'Submitted',
        date: '2026-12-10T18:45:00.000Z',
        note: 'Report submitted for evening lighting outage.',
      },
      {
        stage: 'Under Review',
        date: '2026-12-11T10:00:00.000Z',
        note: 'Circuit junction fault suspected along feeder line B-12.',
      },
      {
        stage: 'In Progress',
        date: '2026-12-13T13:20:00.000Z',
        note: 'Electrical maintenance team replaced damaged relay and tested pole wiring.',
      },
      {
        stage: 'Resolved',
        date: '2026-12-15T17:10:00.000Z',
        note: 'All three streetlights restored and verified operational after sunset.',
      },
    ],
  },
  {
    id: 'CV-2026-1124',
    fullName: 'Marcus Bellamy',
    email: 'marcus.b@example.com',
    category: 'Public Safety',
    title: 'Faded pedestrian crosswalk outside Greenfield School',
    description:
      'The painted zebra crossing markings across Elm Road directly in front of Greenfield Primary School have worn away, and drivers rarely slow down during morning drop-off hours.',
    location: 'Elm Road, Greenfield Primary School',
    image: null,
    status: 'Submitted',
    createdAt: '2026-12-21T07:40:00.000Z',
    updatedAt: '2026-12-21T07:40:00.000Z',
    department: 'Civic Safety Office',
    updates: [
      {
        stage: 'Submitted',
        date: '2026-12-21T07:40:00.000Z',
        note: 'Complaint received and queued for review by the Civic Safety Office.',
      },
    ],
  },
]

export function getDepartmentForCategory(category) {
  const match = CATEGORIES.find((c) => c.label === category)
  return match ? match.department : 'General Municipal Desk'
}

export function generateComplaintId(existingIds = []) {
  const year = new Date().getFullYear()
  const existingSet = new Set(existingIds.map((id) => id.toUpperCase()))
  let candidate = ''
  do {
    const rand = Math.floor(1000 + Math.random() * 9000)
    candidate = `CV-${year}-${rand}`
  } while (existingSet.has(candidate))
  return candidate
}

export function loadComplaints() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) return SAMPLE_COMPLAINTS
    const parsed = JSON.parse(raw)
    if (!Array.isArray(parsed) || parsed.length === 0) return SAMPLE_COMPLAINTS
    return parsed
  } catch {
    return SAMPLE_COMPLAINTS
  }
}

export function saveComplaints(list) {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(list))
    return true
  } catch {
    return false
  }
}

export function formatDate(isoString, includeTime = false) {
  if (!isoString) return ''
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return ''
  const datePart = date.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })
  if (!includeTime) return datePart
  const timePart = date.toLocaleTimeString('en-US', {
    hour: 'numeric',
    minute: '2-digit',
  })
  return `${datePart} · ${timePart}`
}
