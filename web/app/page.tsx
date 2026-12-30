import { Roles } from "@/components/Roles";
import { firstScreen } from "@/lib/build";
import { isGood } from "@/lib/match";

export default function Page() {
  const { site, ranked } = firstScreen();
  return <Roles initial={site} good={ranked.filter((r) => isGood(r.match)).length} />;
}
