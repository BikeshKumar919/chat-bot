import api from "./api";

export const searchCandidates = async (jobId) => {
  const response = await api.post("/candidates/search", {
    job_id: jobId,
  });

  return response.data;
};

export const getCandidateById = async (candidateId) => {
  const response = await api.get(`/candidates/${candidateId}`);
  return response.data;
};

export const evaluateCandidate = async (candidateId, jobId) => {
  const response = await api.post(
    `/candidates/${candidateId}/evaluate`,
    {
      job_id: jobId
    }
  );

  return response.data;
};

export const updateCandidateDecision = async (
  candidateId,
  decisionData
) => {
  const response = await api.put(
    `/candidates/${candidateId}/decision`,
    decisionData
  );

  return response.data;
};