# Static website export

`site/` contains the selected methodology edition as browser-ready files: index.html, technical-notes.html, assets/ and a static Vercel configuration. The two pages share the same root and relative links. There is no website build or cloud computation to run on a hosting provider.

To inspect locally, run `python3 -m http.server 8770 --bind 127.0.0.1 --directory site` and open the loopback URL. The social image and favicon are original, nonquantitative presentation assets. Source Sans 3 and its complete license are included locally.

This is a verified static export. The repository deliberately does not include the complete private authoring builder, restricted review ZIPs, claim registries, frozen evidence files, private analytical orchestration, source data, household-level derivatives or report files. Selected code/synthetic tests are reproducible with the root requirements; they do not reproduce empirical findings or the complete authoring process.

The methodology edition is deployed at [https://retail-journey-analytics.vercel.app/](https://retail-journey-analytics.vercel.app/) through the existing GitHub integration on Vercel Hobby. The production branch is `main`, Root Directory is `site`, Application Preset is Other, install/build commands are empty and Output Directory is `.`. No environment variables, database connection or runtime computation is required. Both pages use absolute canonical and social-image URLs for this destination. Source-code links remain labeled private because the GitHub repository is private. `release-config.example.json` records this destination; it is not a hosting credential or an authoring build configuration.

A later authorized quantitative edition can replace the complete site/ contents using the same production project/domain, after output-specific clearance and approved captures. The deployed site contains only methodology assets. It does not include that alternative edition or its private inputs. The GitHub/Vercel integration deploys the static methodology site on pushes to `main`; it does not run the synthetic test suite. No hosted Power BI report or remote test CI is provided.
