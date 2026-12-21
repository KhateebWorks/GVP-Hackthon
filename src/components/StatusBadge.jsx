export function StatusBadge({ status }) {
  const styles = {
    Submitted: {
      container: 'bg-[#EFEDE7] text-[#354B43] border-[#DDD9CE]',
      dot: 'bg-[#53615B]',
    },
    'Under Review': {
      container: 'bg-[#F8ECE8] text-[#9E4E37] border-[#ECCFC6]',
      dot: 'bg-[#C76B50]',
    },
    'In Progress': {
      container: 'bg-[#E6ECE9] text-[#293B34] border-[#C8D4CE]',
      dot: 'bg-[#354B43]',
    },
    Resolved: {
      container: 'bg-[#354B43] text-[#F6F5F1] border-[#354B43]',
      dot: 'bg-[#A8C4B6]',
    },
  }

  const current = styles[status] || styles.Submitted

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium tracking-wide ${current.container}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${current.dot}`} aria-hidden="true" />
      {status}
    </span>
  )
}
