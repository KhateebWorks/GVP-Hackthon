export function Logo({ light = false, size = 'md' }) {
  const iconSize = size === 'sm' ? 'h-7 w-7' : 'h-8 w-8'
  const textSize = size === 'sm' ? 'text-base' : 'text-[19px]'

  return (
    <span className="inline-flex items-center gap-2.5 select-none">
      <svg
        viewBox="0 0 36 36"
        className={iconSize}
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
      >
        <rect
          width="36"
          height="36"
          rx="10"
          fill={light ? '#F6F5F1' : '#354B43'}
        />
        <path
          d="M10.5 18.75L15.75 23.75L25.5 12.75"
          stroke={light ? '#354B43' : '#F6F5F1'}
          strokeWidth="2.8"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <circle cx="25.25" cy="12" r="3.2" fill="#C76B50" />
      </svg>
      <span
        className={`font-heading font-bold tracking-tight ${textSize} ${
          light ? 'text-[#F6F5F1]' : 'text-[#1E2925]'
        }`}
      >
        Civic<span className={light ? 'text-[#E3A08C]' : 'text-[#354B43]'}>Voice</span>
      </span>
    </span>
  )
}
