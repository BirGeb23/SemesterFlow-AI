export function Brand() {
  return (
    <header className="flex items-center justify-between mx-auto w-full max-w-6xl px-6 py-7 sm:px-10">
      <div className="flex items-center gap-2 text-xl font-bold tracking-tight">
        <svg
          width="34"
          height="34"
          viewBox="0 0 34 34"
          aria-hidden="true"
          fill="none"
        >
          <rect width="34" height="34" rx="10" fill="#5845c6" />
          <path d="M6 14 17 8l11 6-11 6z" fill="white" />
          <path
            d="m7 19 10 5.5L27 19"
            stroke="white"
            strokeWidth="2.4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
        <span>
          SemesterFlow <span className="text-[#5845c6]">AI</span>
        </span>
      </div>
      <span className="environment">
        <span className="hidden sm:inline">Local development</span>
        <span className="sm:hidden">Local</span>
      </span>
    </header>
  );
}
