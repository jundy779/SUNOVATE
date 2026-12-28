import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import type { Principal } from "@sunovate/contracts";
import { CLASSIFICATIONS } from "@sunovate/shared-types";
import { PageHeader } from "@/components/page-elements";
import { apiGet } from "@/lib/api";
import { DraftForm, type TeamOption } from "./draft-form";

export const metadata: Metadata = { title: "Tulis Draf" };

/** Everyone who may write drafts, ordinary staff included (mentor, DEC-20261228-03). */
export default async function NewDraftPage() {
  const { data: me } = await apiGet<Principal>("/auth/me");
  if (!["knowledge:create", "document:create"].every((permission) => me.permissions.includes(permission))) {
    redirect("/unauthorized");
  }
  const { data: allTeams } = await apiGet<TeamOption[]>("/teams");
  const own = new Set(me.teams.map((team) => team.id));
  const teams = me.allTeams ? allTeams : allTeams.filter((team) => own.has(team.id));
  const classifications = CLASSIFICATIONS.slice(0, CLASSIFICATIONS.indexOf(me.clearanceCode) + 1);

  return (
    <>
      <PageHeader
        eyebrow="Basis Pengetahuan"
        title="Tulis draf pengetahuan"
        description="Draf belum tampil di pencarian dan jawaban SAVI AI. Setelah diajukan, bahan terbit bila disetujui ketua tim, lalu Kasi MP atau Kasubdit PMP."
        action={<Link className="button secondary" href="/knowledge">Kembali ke basis pengetahuan</Link>}
      />
      <aside className="governance-strip" aria-label="Ketentuan isi draf">
        <strong>Data contoh saja</strong>
        <span>SUNOVATE masih dalam pengembangan. Jangan memasukkan isi dokumen asli atau rahasia.</span>
      </aside>
      <DraftForm teams={teams} classifications={classifications} />
    </>
  );
}
