export default function CornerMarks({ dark = false }) {
  const cls = dark ? 'corner-mark corner-mark-dark' : 'corner-mark'
  return (
    <>
      <span className={`${cls} cm-tl`} aria-hidden="true" />
      <span className={`${cls} cm-tr`} aria-hidden="true" />
      <span className={`${cls} cm-bl`} aria-hidden="true" />
      <span className={`${cls} cm-br`} aria-hidden="true" />
    </>
  )
}
