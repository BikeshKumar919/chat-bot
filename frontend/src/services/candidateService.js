import api from "./api";

export const searchCandidates = async (jobId) => {
  const response = await api.post("/candidates/search", {
    job_id: jobId,
  });

  return response.data;
};

export const getApplicationById = async (applicationId) => {
  const response = await api.get(`/applications/${applicationId}`);
  return response.data;
};

export const evaluateApplication = async (applicationId) => {
  const response = await api.post(`/applications/${applicationId}/evaluate`);
  return response.data;
};

export const updateApplicationDecision = async (
  applicationId,
  decisionData
) => {
  const response = await api.put(
    `/applications/${applicationId}/decision`,
    decisionData
  );

  return response.data;
};

export const getApplicationResumeUrl = async (applicationId) => {
  const response = await api.get(`/applications/${applicationId}/resume-url`);
  return response.data;
};