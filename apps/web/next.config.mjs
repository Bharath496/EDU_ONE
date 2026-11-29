/** @type {import('next').NextConfig} */
const outputMode = process.env.NEXT_OUTPUT_MODE
const isGithubPages = outputMode === 'export' || (outputMode !== 'server' && process.env.GITHUB_ACTIONS === 'true')
const repositoryName = 'EDU_ONE'
const basePath = isGithubPages ? `/${repositoryName}` : ''

const nextConfig = {
  reactStrictMode: true,
  output: isGithubPages ? 'export' : undefined,
  trailingSlash: true,
  basePath,
  assetPrefix: basePath || undefined,
  images: {
    unoptimized: true,
  },
  experimental: {
    optimizePackageImports: ['lucide-react'],
  },
}

export default nextConfig
