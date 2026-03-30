import { Helmet } from "react-helmet-async";

const BASE_URL = "https://atratechs.com";

interface PageSEOProps {
  title?: string;
  description?: string;
  path: string;
  noIndex?: boolean;
}

export function PageSEO({
  title = "Atra — Terminal",
  description = "Atra Terminal — Market analysis, indicators, and backtesting for smarter trading decisions.",
  path,
  noIndex = false,
}: PageSEOProps) {
  const canonical = `${BASE_URL}${path}`;

  return (
    <Helmet>
      <title>{title}</title>
      <meta name="description" content={description} />
      {noIndex ? (
        <meta name="robots" content="noindex, nofollow" />
      ) : (
        <meta name="robots" content="index, follow" />
      )}
      <link rel="canonical" href={canonical} />
      <meta property="og:url" content={canonical} />
      <meta property="og:title" content={title} />
      <meta property="og:description" content={description} />
    </Helmet>
  );
}
