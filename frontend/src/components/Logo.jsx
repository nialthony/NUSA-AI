export function NusaLogo({ className = "h-9 w-9", alt = "Logo TOMBOL RT09" }) {
  return (
    <img
      src={`${process.env.PUBLIC_URL || ""}/nusa-logo.png`}
      alt={alt}
      data-testid="nusa-logo-img"
      className={`${className} shrink-0 select-none object-contain`}
      draggable="false"
    />
  );
}
