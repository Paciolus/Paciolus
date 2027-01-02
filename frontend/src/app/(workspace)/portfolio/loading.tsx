import { SkeletonPage, CardGridSkeleton } from '@/components/shared'

/**
 * Portfolio Loading Skeleton — shown during page transitions.
 * */
export default function PortfolioLoading() {
  return (
    <SkeletonPage maxWidth="max-w-6xl" titleWidth="w-48" subtitleWidth="w-72">
      <CardGridSkeleton count={6} variant="compact" />
    </SkeletonPage>
  )
}
