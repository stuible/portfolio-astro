import { getCollection } from "astro:content";

/**
 * Every project that's published. Use this (or `getProjectsByIds`) rather than
 * `getCollection("projects")`, which also returns projects marked
 * `enabled: false`.
 */
export const getEnabledProjects = () =>
  getCollection("projects", ({ data }) => data.enabled);

/**
 * Projects by id, in the order given. Fails the build on an id that doesn't
 * exist or is disabled, since its page wouldn't exist. `source` says where the
 * ids came from, for the error message.
 */
export async function getProjectsByIds(ids: string[], source: string) {
  const projects = await getCollection("projects");

  return ids.map((id) => {
    const project = projects.find((x) => x.id === id);
    if (!project) {
      throw new Error(`${source} references unknown project "${id}"`);
    }
    if (!project.data.enabled) {
      throw new Error(`${source} references disabled project "${id}"`);
    }
    return project;
  });
}
