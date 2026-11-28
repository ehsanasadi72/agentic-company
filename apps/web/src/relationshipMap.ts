import type { OrgRelation } from './api';

export const relationshipLabel: Record<OrgRelation['kind'], string> = {
  reports_to: 'reports to',
  consults: 'consults',
  delegates_to: 'delegates to',
  escalates_to: 'escalates to',
  reviews_for: 'reviews for',
  peers: 'peers with',
};

export function relationshipGroups(relations: OrgRelation[]) {
  return {
    reporting: relations.filter(relation => relation.kind === 'reports_to'),
    collaboration: relations.filter(relation => relation.kind !== 'reports_to'),
  };
}
