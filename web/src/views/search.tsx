import { SourcePanel } from "../components/answer/source";
import { SearchControls } from "../components/search/controls";
import { SearchResults } from "../components/search/results";
import { SearchSidebar } from "../components/search/sidebar";
import { useSearch } from "../hooks/use-search";

export function SearchView({ query }: { query: string }) {
  const controller = useSearch(query);

  return (
    <>
      <div>
        <h1>Search</h1>
        <SearchControls query={query} controller={controller} />
        <SearchResults query={query} controller={controller} />
      </div>

      <SourcePanel />

      <details class="panel search-tools">
        <summary>Search tools</summary>
        <SearchSidebar controller={controller} />
      </details>
    </>
  );
}
