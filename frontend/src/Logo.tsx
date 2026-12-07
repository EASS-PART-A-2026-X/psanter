/** The brand mark: a piano's keybed seen as a printed playbill, with two of its
 * keys lit, one in the mood's ink. */
function Logo() {
  return (
    <svg className="logo" viewBox="0 0 32 24" aria-hidden="true">
      <path
        d="M2 21 L9 3 H23 L30 21 Z"
        fill="none"
        stroke="currentColor"
        strokeWidth="2.2"
        strokeLinejoin="miter"
      />
      <path
        d="M4.6 18 H27.4 M5.6 15.5 H26.4 M6.6 13 H25.4 M7.5 10.5 H24.5 M8.5 8 H23.5"
        stroke="currentColor"
        strokeWidth="1"
        opacity="0.5"
      />
      <rect
        className="lit"
        x="11"
        y="11.5"
        width="4"
        height="4"
        transform="rotate(45 13 13.5)"
      />
      <rect
        x="18"
        y="8.5"
        width="4"
        height="4"
        fill="currentColor"
        transform="rotate(45 20 10.5)"
      />
    </svg>
  );
}

export default Logo;
