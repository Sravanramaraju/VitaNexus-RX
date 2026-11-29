import express from "express";
import crypto from "node:crypto";
import cors from "cors";
import helmet from "helmet";
import morgan from "morgan";
import rateLimit from "express-rate-limit";
import bcrypt from "bcryptjs";
import jwt from "jsonwebtoken";
import { config } from "./config.js";
import { prisma } from "./db.js";
import { authenticate, errorHandler, notFound, requestContext } from "./middleware.js";
import { allergySchema, clinicianProfileUpdateSchema, conditionSchema, consultationIndicationUpdateSchema, consultationSchema, draftSchema, followUpSchema, loginSchema, medicationSchema, noteSchema, patientCreateSchema, patientUpdateSchema, profileSchema, registrationSchema } from "./schemas.js";
import { audit, normalizedText, publicClinician, stableHash } from "./utils.js";
import { clinicalSafetyAssessment, adrPrediction, recommendationRankingConfig, recommendations, versions } from "./services/clinicalDemo.js";
import { ADR_INPUT_CONTRACT_VERSION, adrPredictionProvider, buildAdrPredictionInput } from "./services/adrPredictionProvider.js";
import { HGNN_INPUT_CONTRACT_VERSION, buildHgnnPredictionInput, hgnnEventProvider } from "./services/hgnnEventProvider.js";
import { activeSafetyResult, consultationResponse, mapAllergyInput, mapConditionInput, mapMedicationInput, patientInclude, patientResponse } from "./repository.js";
import { buildRecommendationInput } from "./services/recommendationRankingService.js";
import { createClinicalKnowledgeRepository, normalizeClinicalTerm } from "./repositories/clinicalKnowledgeRepository.js";
import { resolveDrug } from "./services/drugResolver.js";
import { isPositiveDrugCentralIndication, POSITIVE_DRUGCENTRAL_INDICATION_RELATIONSHIPS } from "./services/drugcentralRelationships.js";

const asyncRoute = (handler) => (req, res, next) => Promise.resolve(handler(req, res, next)).catch(next);
const tokenFor = (clinician) => jwt.sign({ role: clinician.role }, config.jwtSecret, { subject: clinician.id, expiresIn: config.jwtExpiresIn });
const send = (res, status, data, requestId) => res.status(status).json({ data, requestId });
const forbidden = () => Object.assign(new Error("You do not have access to this record."), { status: 404, code: "NOT_FOUND" });
const conflict = () => Object.assign(new Error("The record has changed. Refresh it and retry your update."), { status: 409, code: "VERSION_CONFLICT" });
const transaction = (operation) => prisma.$transaction(operation, {
  maxWait: 5000,
  timeout: config.databaseTransactionTimeoutMs,
});
const knowledgeRepository = createClinicalKnowledgeRepository(prisma);
const resolveMedication = async (medication) => {
  const resolved = await resolveDrug(prisma, { enteredName: medication.brand || medication.genericName, brand: medication.brand, genericName: medication.genericName });
  return { ...medication, brand: resolved.brand, genericName: resolved.genericName, enteredName: resolved.enteredName, normalizedName: resolved.normalizedName, mappingSource: resolved.mappingSource, mappingVersion: resolved.mappingVersion };
};
const resolveConsultationDrug = async (consultation) => {
  const resolved = await resolveDrug(prisma, { enteredName: consultation.candidateBrand || consultation.candidateGeneric, brand: consultation.candidateBrand, genericName: consultation.candidateGeneric });
  return { ...consultation, candidateBrand: resolved.brand, candidateGeneric: resolved.genericName, candidateEnteredName: resolved.enteredName, candidateNormalizedName: resolved.normalizedName, candidateMappingSource: resolved.mappingSource, candidateMappingVersion: resolved.mappingVersion };
};
const resolveConsultationIndication = async (consultation) => {
  const record = await prisma.drugIndicationKnowledge.findFirst({
    where: {
      id: consultation.indicationId,
      source: "DrugCentral",
      datasetVersion: consultation.indicationDatasetVersion,
    },
  });
  if (!record || normalizedText(record.indication).toLowerCase() !== normalizedText(consultation.indication).toLowerCase()) {
    throw Object.assign(new Error("Select a current DrugCentral indication from the provided terminology results."), { status: 422, code: "INVALID_DATASET_INDICATION" });
  }
  if (!isPositiveDrugCentralIndication(record.relationship)) {
    throw Object.assign(new Error("The selected DrugCentral row is not a positive treatment indication."), { status: 422, code: "INVALID_INDICATION_RELATIONSHIP" });
  }
  return {
    ...consultation,
    indication: record.indication,
    indicationId: record.id,
    indicationNormalized: record.normalizedIndication,
    indicationSource: record.source,
    indicationDatasetVersion: record.datasetVersion,
  };
};

const ensureConsultationIndicationProvenance = async (consultation) => {
  if (consultation.indicationId && consultation.indicationSource === "DrugCentral") return resolveConsultationIndication(consultation);
  const normalizedIndication = normalizeClinicalTerm(consultation.indication);
  const normalizedDrug = normalizeClinicalTerm(consultation.candidateGeneric);
  const candidateMatch = await prisma.drugIndicationKnowledge.findFirst({
    where: { normalizedIndication, normalizedDrug, source: "DrugCentral", relationship: { in: POSITIVE_DRUGCENTRAL_INDICATION_RELATIONSHIPS, mode: "insensitive" } },
    orderBy: { importedAt: "desc" },
  });
  const record = candidateMatch || await prisma.drugIndicationKnowledge.findFirst({
    where: { normalizedIndication, source: "DrugCentral", relationship: { in: POSITIVE_DRUGCENTRAL_INDICATION_RELATIONSHIPS, mode: "insensitive" } },
    orderBy: { importedAt: "desc" },
  });
  if (!record) return consultation;
  const provenance = {
    indication: record.indication,
    indicationId: record.id,
    indicationNormalized: record.normalizedIndication,
    indicationSource: record.source,
    indicationDatasetVersion: record.datasetVersion,
  };
  await prisma.consultation.update({ where: { id: consultation.id }, data: provenance });
  return { ...consultation, ...provenance };
};

const getPatient = async (client, clinicianId, id, include = patientInclude) => {
  const patient = await client.patient.findFirst({ where: { id, clinicianId, deletedAt: null }, ...(include ? { include } : {}) });
  if (!patient) throw forbidden();
  return patient;
};
const getConsultation = async (client, clinicianId, id, includePatient = true) => {
  const consultation = await client.consultation.findFirst({
    where: { id, clinicianId, patient: { deletedAt: null } },
    include: { patient: includePatient ? { include: { conditions: { where: { isActive: true } }, medications: true } } : false, followUps: { orderBy: { createdAt: "desc" } }, notes: { orderBy: { updatedAt: "desc" }, take: 1 }, analyses: { orderBy: { createdAt: "desc" } }, adrPredictions: { orderBy: { createdAt: "desc" }, take: 1 }, hgnnEventPredictions: { orderBy: { createdAt: "desc" }, take: 1 }, recommendations: { orderBy: { createdAt: "desc" }, take: 1 } },
  });
  if (!consultation) throw forbidden();
  return consultation;
};

const replaceProfileCollection = async (req, res, entity, schema, mapper) => {
  const body = profileSchema.parse(req.body);
  const items = body.items.map((item) => schema.parse(item));
  const mappedItems = entity === "medications" ? await Promise.all(items.map(resolveMedication)) : items;
  const patient = await getPatient(prisma, req.auth.clinicianId, req.params.patientId, false);
  if (body.expectedVersion && patient.version !== body.expectedVersion) throw conflict();
  const relation = entity === "conditions" ? "conditions" : entity === "allergies" ? "allergies" : "medications";
  const result = await transaction(async (tx) => {
    await tx[entity === "conditions" ? "patientCondition" : entity === "allergies" ? "patientAllergy" : "patientMedication"].deleteMany({ where: { patientId: patient.id } });
    await tx.patient.update({ data: { [relation]: { create: mappedItems.map(mapper) }, version: { increment: 1 } }, where: { id: patient.id } });
    await tx.adrPrediction.deleteMany({ where: { consultation: { patientId: patient.id } } });
    await tx.hgnnEventPrediction.deleteMany({ where: { consultation: { patientId: patient.id } } });
    await tx.recommendationSet.deleteMany({ where: { consultation: { patientId: patient.id } } });
    await tx.clinicalAnalysis.deleteMany({ where: { consultation: { patientId: patient.id } } });
    const updated = await getPatient(tx, req.auth.clinicianId, patient.id);
    await audit(tx, { actorId: req.auth.clinicianId, action: `PATIENT_${entity.toUpperCase()}_REPLACED`, entityType: "Patient", entityId: patient.id, requestId: req.requestId, metadata: { count: items.length } });
    return updated;
  });
  send(res, 200, patientResponse(result), req.requestId);
};

const termMatchScore = (record, query, fields) => {
  if (!query) return 0;
  let best = fields.length * 4;
  for (let index = 0; index < fields.length; index += 1) {
    const value = String(record[fields[index]] || "");
    if (!value) continue;
    let score = fields.length * 4 + index;
    if (value === query) score = index * 4;
    else if (value.startsWith(query)) score = index * 4 + 1;
    else if (value.split(/\s+/).some((word) => word.startsWith(query))) score = index * 4 + 2;
    else if (value.includes(query)) score = fields.length * 3 + index;
    if (score < best) best = score;
  }
  return best;
};

export const rankTerminologyRecords = (records, query, fields, limit) => [...records]
  .sort((first, second) => {
    const firstRank = termMatchScore(first, query, fields);
    const secondRank = termMatchScore(second, query, fields);
    if (firstRank !== secondRank) return firstRank - secondRank;
    return fields.map((field) => String(first[field] || "")).join(" ")
      .localeCompare(fields.map((field) => String(second[field] || "")).join(" "));
  })
  .slice(0, limit);

export const createApp = () => {
  const app = express();
  app.disable("x-powered-by");
  app.use(requestContext);
  app.use(helmet());
  app.use(cors({ origin: (origin, callback) => callback(null, config.isCorsOriginAllowed(origin)), credentials: false }));
  app.use(express.json({ limit: "1mb" }));
  app.use(morgan(config.isProduction ? "combined" : "dev"));

  app.get("/api/v1/health", (req, res) => send(res, 200, { status: "ok", service: "vitanexus-rx-api", timestamp: new Date().toISOString() }, req.requestId));
  app.get("/api/v1/ready", asyncRoute(async (req, res) => { await prisma.$queryRaw`SELECT 1`; send(res, 200, { status: "ready" }, req.requestId); }));

  const authLimiter = rateLimit({ windowMs: 15 * 60 * 1000, limit: 10, standardHeaders: "draft-8", legacyHeaders: false, handler: (req, res) => res.status(429).json({ error: { code: "RATE_LIMITED", message: "Too many authentication attempts. Try again later." }, requestId: req.requestId }) });
  app.post("/api/v1/auth/register", authLimiter, asyncRoute(async (req, res) => {
    const input = registrationSchema.parse(req.body);
    const passwordHash = await bcrypt.hash(input.password, 12);
    const clinician = await transaction(async (tx) => {
      const { password, ...profile } = input;
      void password;
      const created = await tx.clinician.create({ data: { ...profile, passwordHash } });
      await audit(tx, { actorId: created.id, action: "CLINICIAN_REGISTERED", entityType: "Clinician", entityId: created.id, requestId: req.requestId });
      return created;
    });
    send(res, 201, { clinician: publicClinician(clinician), accessToken: tokenFor(clinician), tokenType: "Bearer", expiresIn: config.jwtExpiresIn }, req.requestId);
  }));
  app.post("/api/v1/auth/login", authLimiter, asyncRoute(async (req, res) => {
    const input = loginSchema.parse(req.body);
    const clinician = await prisma.clinician.findUnique({ where: { email: input.email } });
    if (!clinician || !(await bcrypt.compare(input.password, clinician.passwordHash))) throw Object.assign(new Error("Invalid email or password."), { status: 401, code: "INVALID_CREDENTIALS" });
    await audit(prisma, { actorId: clinician.id, action: "CLINICIAN_LOGGED_IN", entityType: "Clinician", entityId: clinician.id, requestId: req.requestId });
    send(res, 200, { clinician: publicClinician(clinician), accessToken: tokenFor(clinician), tokenType: "Bearer", expiresIn: config.jwtExpiresIn }, req.requestId);
  }));
  app.get("/api/v1/auth/me", authenticate, asyncRoute(async (req, res) => {
    const clinician = await prisma.clinician.findUniqueOrThrow({ where: { id: req.auth.clinicianId } });
    send(res, 200, publicClinician(clinician), req.requestId);
  }));
  app.patch("/api/v1/auth/me", authenticate, asyncRoute(async (req, res) => {
    const input = clinicianProfileUpdateSchema.parse(req.body);
    const emailOwner = await prisma.clinician.findFirst({ where: { email: input.email, id: { not: req.auth.clinicianId } }, select: { id: true } });
    if (emailOwner) throw Object.assign(new Error("That email address is already registered."), { status: 409, code: "EMAIL_IN_USE" });
    const clinician = await transaction(async (tx) => {
      const updated = await tx.clinician.update({ where: { id: req.auth.clinicianId }, data: input });
      await audit(tx, { actorId: updated.id, action: "CLINICIAN_CONTACT_UPDATED", entityType: "Clinician", entityId: updated.id, requestId: req.requestId, metadata: { fields: ["email", "phone"] } });
      return updated;
    });
    send(res, 200, publicClinician(clinician), req.requestId);
  }));
  app.post("/api/v1/auth/logout", authenticate, asyncRoute(async (req, res) => {
    await audit(prisma, { actorId: req.auth.clinicianId, action: "CLINICIAN_LOGGED_OUT", entityType: "Clinician", entityId: req.auth.clinicianId, requestId: req.requestId });
    send(res, 200, { loggedOut: true, message: "Discard the access token on the client." }, req.requestId);
  }));

  app.get("/api/v1/patients", authenticate, asyncRoute(async (req, res) => {
    const query = String(req.query.q || "").trim();
    const status = String(req.query.status || "").toLowerCase();
    const includeFull = String(req.query.include || "").toLowerCase() === "full";
    const patients = await prisma.patient.findMany({
      where: {
        clinicianId: req.auth.clinicianId,
        deletedAt: null,
        ...(query ? { OR: [{ name: { contains: query, mode: "insensitive" } }, { publicId: { contains: query, mode: "insensitive" } }] } : {}),
      },
      include: includeFull
        ? patientInclude
        : { consultations: { select: { id: true, status: true, createdAt: true }, orderBy: { createdAt: "desc" } } },
      orderBy: { updatedAt: "desc" },
      take: Math.min(Number(req.query.limit || 50), 100),
    });
    const matchesStatus = (patient) => !status || patient.consultations[0]?.status.toLowerCase().replace("_", "-") === status;
    const items = includeFull
      ? patients.filter(matchesStatus).map(patientResponse)
      : patients.map((patient) => ({
          id: patient.id,
          publicId: patient.publicId,
          name: patient.name,
          age: patient.age,
          gender: patient.gender,
          updatedAt: patient.updatedAt,
          latestConsultation: patient.consultations[0] || null,
          consultationCount: patient.consultations.length,
        })).filter(matchesStatus);
    send(res, 200, { items, count: items.length }, req.requestId);
  }));
  app.post("/api/v1/patients", authenticate, asyncRoute(async (req, res) => {
    const input = patientCreateSchema.parse(req.body);
    const resolvedMedications = await Promise.all(input.medications.map(resolveMedication));
    const patient = await transaction(async (tx) => {
      const number = await tx.patient.count({ where: { clinicianId: req.auth.clinicianId } }) + 1;
      const created = await tx.patient.create({ data: { clinicianId: req.auth.clinicianId, publicId: `P-${String(number).padStart(4, "0")}-${crypto.randomUUID().slice(0, 4).toUpperCase()}`, name: input.name, age: input.age, gender: input.gender, conditions: { create: input.conditions.map(mapConditionInput) }, allergies: { create: input.allergies.map(mapAllergyInput) }, medications: { create: resolvedMedications.map(mapMedicationInput) } }, include: patientInclude });
      await audit(tx, { actorId: req.auth.clinicianId, action: "PATIENT_CREATED", entityType: "Patient", entityId: created.id, requestId: req.requestId });
      return created;
    });
    send(res, 201, patientResponse(patient), req.requestId);
  }));
  app.get("/api/v1/patients/:patientId", authenticate, asyncRoute(async (req, res) => send(res, 200, patientResponse(await getPatient(prisma, req.auth.clinicianId, req.params.patientId)), req.requestId)));
  app.patch("/api/v1/patients/:patientId", authenticate, asyncRoute(async (req, res) => {
    const input = patientUpdateSchema.parse(req.body);
    const existing = await getPatient(prisma, req.auth.clinicianId, req.params.patientId, false);
    if (input.expectedVersion && existing.version !== input.expectedVersion) throw conflict();
    const resolvedMedications = input.medications ? await Promise.all(input.medications.map(resolveMedication)) : null;
    const patient = await transaction(async (tx) => {
      const data = { ...(input.name !== undefined ? { name: input.name } : {}), ...(input.age !== undefined ? { age: input.age } : {}), ...(input.gender !== undefined ? { gender: input.gender } : {}), version: { increment: 1 } };
      if (input.conditions) data.conditions = { deleteMany: {}, create: input.conditions.map(mapConditionInput) };
      if (input.allergies) data.allergies = { deleteMany: {}, create: input.allergies.map(mapAllergyInput) };
      if (resolvedMedications) data.medications = { deleteMany: {}, create: resolvedMedications.map(mapMedicationInput) };
      await tx.patient.update({ where: { id: existing.id }, data });
      await tx.adrPrediction.deleteMany({ where: { consultation: { patientId: existing.id } } });
      await tx.hgnnEventPrediction.deleteMany({ where: { consultation: { patientId: existing.id } } });
      await tx.recommendationSet.deleteMany({ where: { consultation: { patientId: existing.id } } });
      await tx.clinicalAnalysis.deleteMany({ where: { consultation: { patientId: existing.id } } });
      const updated = await getPatient(tx, req.auth.clinicianId, existing.id);
      await audit(tx, { actorId: req.auth.clinicianId, action: "PATIENT_UPDATED", entityType: "Patient", entityId: existing.id, requestId: req.requestId });
      return updated;
    });
    send(res, 200, patientResponse(patient), req.requestId);
  }));
  app.delete("/api/v1/patients/:patientId", authenticate, asyncRoute(async (req, res) => {
    const patient = await getPatient(prisma, req.auth.clinicianId, req.params.patientId, false);
    await transaction(async (tx) => { await tx.patient.update({ where: { id: patient.id }, data: { deletedAt: new Date(), version: { increment: 1 } } }); await audit(tx, { actorId: req.auth.clinicianId, action: "PATIENT_ARCHIVED", entityType: "Patient", entityId: patient.id, requestId: req.requestId }); });
    res.status(204).end();
  }));
  app.put("/api/v1/patients/:patientId/conditions", authenticate, asyncRoute((req, res) => replaceProfileCollection(req, res, "conditions", conditionSchema, mapConditionInput)));
  app.put("/api/v1/patients/:patientId/allergies", authenticate, asyncRoute((req, res) => replaceProfileCollection(req, res, "allergies", allergySchema, mapAllergyInput)));
  app.put("/api/v1/patients/:patientId/medications", authenticate, asyncRoute((req, res) => replaceProfileCollection(req, res, "medications", medicationSchema, mapMedicationInput)));

  app.post("/api/v1/patients/:patientId/consultations", authenticate, asyncRoute(async (req, res) => {
    const input = await resolveConsultationDrug(await resolveConsultationIndication(consultationSchema.parse(req.body)));
    const patient = await getPatient(prisma, req.auth.clinicianId, req.params.patientId, false);
    const consultation = await transaction(async (tx) => { const created = await tx.consultation.create({ data: { patientId: patient.id, clinicianId: req.auth.clinicianId, ...input } }); await audit(tx, { actorId: req.auth.clinicianId, action: "CONSULTATION_CREATED", entityType: "Consultation", entityId: created.id, requestId: req.requestId }); return created; });
    send(res, 201, consultationResponse(consultation), req.requestId);
  }));
  app.get("/api/v1/consultations/:consultationId", authenticate, asyncRoute(async (req, res) => send(res, 200, consultationResponse(await getConsultation(prisma, req.auth.clinicianId, req.params.consultationId)), req.requestId)));
  app.patch("/api/v1/consultations/:consultationId/indication", authenticate, asyncRoute(async (req, res) => {
    const change = consultationIndicationUpdateSchema.parse(req.body);
    const existing = await getConsultation(prisma, req.auth.clinicianId, req.params.consultationId);
    if (change.expectedVersion && change.expectedVersion !== existing.version) throw conflict();
    const resolved = await resolveConsultationIndication({ ...existing, ...change });
    const updated = await transaction(async (tx) => {
      await tx.adrPrediction.deleteMany({ where: { consultationId: existing.id } });
      await tx.hgnnEventPrediction.deleteMany({ where: { consultationId: existing.id } });
      await tx.recommendationSet.deleteMany({ where: { consultationId: existing.id } });
      const record = await tx.consultation.update({
        where: { id: existing.id },
        data: {
          indication: resolved.indication,
          indicationId: resolved.indicationId,
          indicationNormalized: resolved.indicationNormalized,
          indicationSource: resolved.indicationSource,
          indicationDatasetVersion: resolved.indicationDatasetVersion,
          version: { increment: 1 },
        },
      });
      await audit(tx, { actorId: req.auth.clinicianId, action: "CONSULTATION_INDICATION_CORRECTED", entityType: "Consultation", entityId: existing.id, requestId: req.requestId, metadata: { previousIndication: existing.indication, indication: resolved.indication, modelCoverage: "FULL" } });
      return record;
    });
    send(res, 200, consultationResponse(updated), req.requestId);
  }));
  app.patch("/api/v1/consultations/:consultationId/notes", authenticate, asyncRoute(async (req, res) => {
    const input = noteSchema.parse(req.body); const consultation = await getConsultation(prisma, req.auth.clinicianId, req.params.consultationId, false);
    const note = await transaction(async (tx) => { const created = await tx.doctorNote.create({ data: { consultationId: consultation.id, authorId: req.auth.clinicianId, text: input.text } }); await audit(tx, { actorId: req.auth.clinicianId, action: "CONSULTATION_NOTE_APPENDED", entityType: "Consultation", entityId: consultation.id, requestId: req.requestId }); return created; });
    send(res, 201, { id: note.id, text: note.text, version: note.version, createdAt: note.createdAt }, req.requestId);
  }));

  app.post("/api/v1/consultations/:consultationId/clinical-safety-assessment", authenticate, asyncRoute(async (req, res) => {
    const consultation = await getConsultation(prisma, req.auth.clinicianId, req.params.consultationId);
    const input = { consultation: { id: consultation.id, candidateGeneric: consultation.candidateGeneric }, patient: consultation.patient };
    const inputHash = stableHash(input); const result = await clinicalSafetyAssessment({ ...input, knowledgeRepository });
    const analysis = await transaction(async (tx) => { const created = await tx.clinicalAnalysis.upsert({ where: { consultationId_type_engineVersion: { consultationId: consultation.id, type: "SAFETY", engineVersion: versions.ENGINE_VERSION } }, update: { result, inputHash }, create: { consultationId: consultation.id, type: "SAFETY", result, inputHash, engineVersion: versions.ENGINE_VERSION } }); await audit(tx, { actorId: req.auth.clinicianId, action: "SAFETY_ASSESSMENT_GENERATED", entityType: "Consultation", entityId: consultation.id, requestId: req.requestId, metadata: { engineVersion: versions.ENGINE_VERSION } }); return created; });
    send(res, 200, { id: analysis.id, ...result }, req.requestId);
  }));
  app.get("/api/v1/consultations/:consultationId/clinical-safety-assessment", authenticate, asyncRoute(async (req, res) => { const consultation = await getConsultation(prisma, req.auth.clinicianId, req.params.consultationId); const record = consultation.analyses.find((item) => item.type === "SAFETY" && item.engineVersion === versions.ENGINE_VERSION); if (!record) throw Object.assign(new Error("No current safety assessment has been generated."), { status: 404, code: "ASSESSMENT_NOT_FOUND" }); send(res, 200, activeSafetyResult(record.result), req.requestId); }));

  app.post("/api/v1/consultations/:consultationId/adr-predictions", authenticate, asyncRoute(async (req, res) => {
    const storedConsultation = await getConsultation(prisma, req.auth.clinicianId, req.params.consultationId); const consultation = await ensureConsultationIndicationProvenance(storedConsultation); const input = buildAdrPredictionInput({ consultation, patient: consultation.patient, requestId: req.requestId }); const inputHash = stableHash(input); const result = await adrPrediction(input); const modelVersion = result.versions?.lightgbm || versions.MODEL_VERSION;
    const prediction = await transaction(async (tx) => { const created = await tx.adrPrediction.upsert({ where: { consultationId_modelVersion_inputHash: { consultationId: consultation.id, modelVersion, inputHash } }, update: { result }, create: { consultationId: consultation.id, result, inputHash, modelVersion } }); await audit(tx, { actorId: req.auth.clinicianId, action: "ADR_PREDICTION_GENERATED", entityType: "Consultation", entityId: consultation.id, requestId: req.requestId, metadata: { modelName: versions.MODEL_NAME, modelVersion, providerName: versions.ADR_PROVIDER_NAME, inputContractVersion: ADR_INPUT_CONTRACT_VERSION, status: result.status } }); return created; });
    send(res, 200, { id: prediction.id, ...result }, req.requestId);
  }));
  const getAdrPrediction = asyncRoute(async (req, res) => { const consultation = await getConsultation(prisma, req.auth.clinicianId, req.params.consultationId); const record = consultation.adrPredictions.find((item) => item.result?.inputContractVersion === ADR_INPUT_CONTRACT_VERSION); if (!record) throw Object.assign(new Error("No current ADR prediction has been generated."), { status: 404, code: "PREDICTION_NOT_FOUND" }); send(res, 200, { id: record.id, ...record.result }, req.requestId); });
  app.get("/api/v1/consultations/:consultationId/adr-predictions", authenticate, getAdrPrediction);
  app.get("/api/v1/consultations/:consultationId/adr-prediction", authenticate, getAdrPrediction);
  const eventProfile = async (req, res, force = false) => {
    const consultation = await getConsultation(prisma, req.auth.clinicianId, req.params.consultationId);
    const input = buildHgnnPredictionInput({ consultation, patient: consultation.patient, requestId: req.requestId });
    const modelStatus = await hgnnEventProvider.getStatus();
    if (modelStatus.status !== "READY") {
      await audit(prisma, { actorId: req.auth.clinicianId, action: "HGNN_EVENT_PROFILE_UNAVAILABLE", entityType: "Consultation", entityId: consultation.id, requestId: req.requestId, metadata: { status: modelStatus.status } });
      return send(res, 200, modelStatus, req.requestId);
    }
    const inputHash = stableHash({
      patient: input.patient,
      candidateDrug: input.candidateDrug,
      indication: input.indication,
      modelVersion: modelStatus.modelVersion,
      checkpointVersion: modelStatus.checkpointVersion,
      graphSchemaVersion: modelStatus.graphSchemaVersion,
      featureSchemaVersion: modelStatus.featureSchemaVersion,
      eventVocabularyVersion: modelStatus.eventVocabularyVersion,
    });
    if (!force) {
      const existing = await prisma.hgnnEventPrediction.findUnique({
        where: { consultationId_modelVersion_checkpointVersion_inputHash: {
          consultationId: consultation.id,
          modelVersion: modelStatus.modelVersion,
          checkpointVersion: modelStatus.checkpointVersion,
          inputHash,
        } },
      });
      if (existing) return send(res, 200, { id: existing.id, ...existing.result, cached: true }, req.requestId);
    }
    const result = await hgnnEventProvider.predict(input);
    if (!["SUCCESS", "DEGRADED_COVERAGE"].includes(result.status)) {
      await audit(prisma, { actorId: req.auth.clinicianId, action: "HGNN_EVENT_PROFILE_FAILED", entityType: "Consultation", entityId: consultation.id, requestId: req.requestId, metadata: { status: result.status, providerVersion: result.providerVersion } });
      return send(res, 200, result, req.requestId);
    }
    if (result.modelVersion !== modelStatus.modelVersion || result.checkpointVersion !== modelStatus.checkpointVersion) {
      return send(res, 200, { ...result, status: "ARTIFACT_MISMATCH", events: [], message: "HGNN model metadata changed during inference; no event profile was persisted." }, req.requestId);
    }
    const persistedResult = { ...result, inputHash };
    const record = await transaction(async (tx) => {
      const created = await tx.hgnnEventPrediction.upsert({
        where: { consultationId_modelVersion_checkpointVersion_inputHash: { consultationId: consultation.id, modelVersion: result.modelVersion, checkpointVersion: result.checkpointVersion, inputHash } },
        update: { result: persistedResult, status: result.status, coverageStatus: result.coverage.status, generatedAt: new Date(result.generatedAt) },
        create: {
          consultationId: consultation.id,
          result: persistedResult,
          modelVersion: result.modelVersion,
          checkpointVersion: result.checkpointVersion,
          modelStage: result.modelStage,
          validationStatus: result.validationStatus,
          inputHash,
          coverageStatus: result.coverage.status,
          status: result.status,
          generatedAt: new Date(result.generatedAt),
        },
      });
      await audit(tx, { actorId: req.auth.clinicianId, action: "HGNN_EVENT_PROFILE_GENERATED", entityType: "Consultation", entityId: consultation.id, requestId: req.requestId, metadata: { modelVersion: result.modelVersion, checkpointVersion: result.checkpointVersion, modelStage: result.modelStage, status: result.status, coverageStatus: result.coverage.status, eventCount: result.events.length, inputContractVersion: HGNN_INPUT_CONTRACT_VERSION, rankingInfluence: "none" } });
      return created;
    });
    return send(res, 200, { id: record.id, ...persistedResult, cached: false }, req.requestId);
  };
  app.get("/api/v1/consultations/:consultationId/adverse-event-risks", authenticate, asyncRoute((req, res) => eventProfile(req, res, false)));
  app.post("/api/v1/consultations/:consultationId/adverse-event-risks", authenticate, asyncRoute((req, res) => eventProfile(req, res, true)));

  app.post("/api/v1/consultations/:consultationId/recommendations", authenticate, asyncRoute(async (req, res) => {
    const storedConsultation = await getConsultation(prisma, req.auth.clinicianId, req.params.consultationId); const consultation = await ensureConsultationIndicationProvenance(storedConsultation); const storedSafety = consultation.analyses.find((item) => item.type === "SAFETY"); const safety = storedSafety?.engineVersion === versions.ENGINE_VERSION ? activeSafetyResult(storedSafety.result) : await clinicalSafetyAssessment({ consultation, patient: consultation.patient, knowledgeRepository }); const result = await recommendations({ consultation, patient: consultation.patient, knowledgeRepository, requestId: req.requestId }); const modelVersions = result.find((item) => item.ml?.versions)?.ml?.versions || { status: "ML_UNAVAILABLE" }; const inputHash = stableHash(buildRecommendationInput({ consultation, patient: consultation.patient, safety, candidates: result, modelVersions })); const recommendationVersion = `${versions.ENGINE_VERSION}|${recommendationRankingConfig.configId}|${stableHash(modelVersions).slice(0, 12)}`;
    const record = await transaction(async (tx) => { const created = await tx.recommendationSet.upsert({ where: { consultationId_engineVersion_inputHash: { consultationId: consultation.id, engineVersion: recommendationVersion, inputHash } }, update: { recommendations: result }, create: { consultationId: consultation.id, recommendations: result, inputHash, engineVersion: recommendationVersion } }); await audit(tx, { actorId: req.auth.clinicianId, action: "RECOMMENDATIONS_GENERATED", entityType: "Consultation", entityId: consultation.id, requestId: req.requestId, metadata: { rankingConfigId: recommendationRankingConfig.configId, weightsStatus: recommendationRankingConfig.weightsStatus, modelVersions } }); return created; });
    send(res, 200, { id: record.id, status: modelVersions.status === "ML_UNAVAILABLE" ? "ML_ENHANCED_RANKING_UNAVAILABLE" : "ML_ENHANCED_DATASET_BACKED_EVALUATION", disclaimer: "DrugCentral supplies same-indication candidates. Major DDIs and high drug-disease restrictions are flagged before ranking; fully evaluated candidates use the configured 50/30/20 safety-aware formula. FAERS-derived LightGBM risk is not population incidence.", ranking: recommendationRankingConfig, recommendations: result }, req.requestId);
  }));
  app.get("/api/v1/consultations/:consultationId/recommendations", authenticate, asyncRoute(async (req, res) => { const consultation = await getConsultation(prisma, req.auth.clinicianId, req.params.consultationId); const currentPrefix = `${versions.ENGINE_VERSION}|${recommendationRankingConfig.configId}|`; const record = consultation.recommendations.find((item) => item.engineVersion?.startsWith(currentPrefix)); if (!record) throw Object.assign(new Error("No current recommendations have been generated."), { status: 404, code: "RECOMMENDATIONS_NOT_FOUND" }); send(res, 200, { status: "PERSISTED_ML_ENHANCED_EVALUATION", disclaimer: "Major DDIs and high drug-disease restrictions are flagged before ranking. Fully evaluated candidates use uncertainty-adjusted LightGBM risk, DDInter risk, and DrugCentral drug-disease risk; LightGBM risk is not population incidence.", engineVersion: record.engineVersion, ranking: recommendationRankingConfig, recommendations: record.recommendations }, req.requestId); }));

  app.post("/api/v1/consultations/:consultationId/follow-ups", authenticate, asyncRoute(async (req, res) => { const input = followUpSchema.parse(req.body); const consultation = await getConsultation(prisma, req.auth.clinicianId, req.params.consultationId, false); const followUp = await transaction(async (tx) => { const created = await tx.followUp.create({ data: { consultationId: consultation.id, authorId: req.auth.clinicianId, ...input } }); await tx.consultation.update({ where: { id: consultation.id }, data: { status: "COMPLETED", version: { increment: 1 } } }); await audit(tx, { actorId: req.auth.clinicianId, action: "FOLLOW_UP_APPENDED", entityType: "Consultation", entityId: consultation.id, requestId: req.requestId }); return created; }); send(res, 201, followUp, req.requestId); }));
  app.get("/api/v1/consultations/:consultationId/follow-ups", authenticate, asyncRoute(async (req, res) => { const consultation = await getConsultation(prisma, req.auth.clinicianId, req.params.consultationId); send(res, 200, consultation.followUps, req.requestId); }));

  const terminologyLimit = (value) => Math.max(1, Math.min(Number(value || 30), 50));
  // Dataset search columns are normalized to lowercase. Normalize the clinician's
  // input in the same way so `Fe`, `fe`, and `FE` always produce the same list.
  const terminologyQuery = (value) => normalizedText(String(value || "")).toLowerCase();
  const terminologySearch = async (model, where, query, fields, limit, distinct) => {
    const records = await prisma[model].findMany({ where, ...(distinct ? { distinct } : {}), take: 400 });
    return query ? rankTerminologyRecords(records, query, fields, limit) : records.slice(0, limit);
  };
  const prefixFirstSearch = async (model, prefixWhere, containsWhere, query, fields, limit, distinct) => {
    const prefixRecords = await prisma[model].findMany({ where: prefixWhere, ...(distinct ? { distinct } : {}), take: 400 });
    if (prefixRecords.length) return rankTerminologyRecords(prefixRecords, query, fields, limit);
    return terminologySearch(model, containsWhere, query, fields, limit, distinct);
  };
  const medicationItems = (records) => records.map((item) => ({ id: item.id, enteredName: item.brand, normalizedName: item.normalizedBrand, brand: item.brand, genericName: item.generic, mappingSource: item.source, mappingVersion: item.version }));
  const medicationItemsWithCoverage = async (records) => {
    const items = medicationItems(records);
    const genericNames = [...new Set(items.map((item) => item.genericName))];
    const coverage = await adrPredictionProvider.checkTerms({ candidates: genericNames, medications: genericNames });
    if (coverage.status !== "ok") return items.map((item) => ({ ...item, candidateModelSupported: null, currentMedicationModelSupported: null }));
    const candidateCoverage = new Map(coverage.candidates.map((item) => [item.input, item.supported]));
    const medicationCoverage = new Map(coverage.medications.map((item) => [item.input, item.supported]));
    return items.map((item) => ({ ...item, candidateModelSupported: candidateCoverage.get(item.genericName) ?? false, currentMedicationModelSupported: medicationCoverage.get(item.genericName) ?? false }));
  };
  // Dataset terminology contains no patient data. Keeping these read-only lookups
  // public lets the clinical form recover even if an older browser session expires.
  app.get("/api/v1/terminology/medications", asyncRoute(async (req, res) => {
    const q = terminologyQuery(req.query.q);
    const limit = terminologyLimit(req.query.limit);
    let records;
    if (q) {
      const [brandPrefix, genericPrefix] = await Promise.all([
        prisma.medicationTerminology.findMany({ where: { normalizedBrand: { startsWith: q } }, orderBy: { brand: "asc" }, take: 200 }),
        prisma.medicationTerminology.findMany({ where: { normalizedGeneric: { startsWith: q } }, orderBy: { brand: "asc" }, take: 200 }),
      ]);
      const merged = [...brandPrefix, ...genericPrefix].filter((item, index, list) => list.findIndex((other) => other.id === item.id) === index);
      records = merged.length
        ? rankTerminologyRecords(merged, q, ["normalizedBrand", "normalizedGeneric"], limit)
        : await terminologySearch("medicationTerminology", { OR: [{ normalizedBrand: { contains: q } }, { normalizedGeneric: { contains: q } }] }, q, ["normalizedBrand", "normalizedGeneric"], limit);
    } else {
      records = await terminologySearch("medicationTerminology", {}, q, ["normalizedBrand", "normalizedGeneric"], limit);
    }
    send(res, 200, { items: await medicationItemsWithCoverage(records) }, req.requestId);
  }));
  app.get("/api/v1/terminology/brands", asyncRoute(async (req, res) => { const q = terminologyQuery(req.query.q); const limit = terminologyLimit(req.query.limit); const records = q ? await prefixFirstSearch("medicationTerminology", { normalizedBrand: { startsWith: q } }, { normalizedBrand: { contains: q } }, q, ["normalizedBrand"], limit) : await terminologySearch("medicationTerminology", {}, q, ["normalizedBrand"], limit); send(res, 200, { items: medicationItems(records) }, req.requestId); }));
  app.get("/api/v1/terminology/generics", asyncRoute(async (req, res) => { const q = terminologyQuery(req.query.q); const limit = terminologyLimit(req.query.limit); const records = q ? await prefixFirstSearch("medicationTerminology", { normalizedGeneric: { startsWith: q } }, { normalizedGeneric: { contains: q } }, q, ["normalizedGeneric"], 400, ["normalizedGeneric"]) : await terminologySearch("medicationTerminology", {}, q, ["normalizedGeneric"], 400, ["normalizedGeneric"]); const unique = records.slice(0, limit); send(res, 200, { items: medicationItems(unique) }, req.requestId); }));
  app.get("/api/v1/terminology/indications", asyncRoute(async (req, res) => {
    const q = terminologyQuery(req.query.q); const limit = terminologyLimit(req.query.limit);
    const positiveRelationship = { relationship: { in: POSITIVE_DRUGCENTRAL_INDICATION_RELATIONSHIPS, mode: "insensitive" }, NOT: { normalizedIndication: "n" } };
    const records = q
      ? await prefixFirstSearch("drugIndicationKnowledge", { ...positiveRelationship, normalizedIndication: { startsWith: q } }, { ...positiveRelationship, normalizedIndication: { contains: q } }, q, ["normalizedIndication"], 400, ["normalizedIndication"])
      : await terminologySearch("drugIndicationKnowledge", positiveRelationship, q, ["normalizedIndication"], 400, ["normalizedIndication"]);
    const unique = records.filter((item, index, list) => list.findIndex((candidate) => candidate.normalizedIndication === item.normalizedIndication) === index).slice(0, limit);
    const coverage = await adrPredictionProvider.checkTerms({ indications: unique.map((item) => item.indication) });
    const supported = coverage.status === "ok" ? new Map(coverage.indications.map((item) => [item.input, item.supported])) : new Map();
    send(res, 200, { items: unique.map((item) => ({ id: item.id, display: item.indication, normalizedName: item.normalizedIndication, source: item.source, datasetVersion: item.datasetVersion, relationship: item.relationship, modelSupported: supported.get(item.indication) ?? null })) }, req.requestId);
  }));
  app.get("/api/v1/terminology/conditions", asyncRoute(async (req, res) => { const q = terminologyQuery(req.query.q); const limit = terminologyLimit(req.query.limit); const fields = ["normalizedDisease", "normalizedConceptName", "normalizedSnomedName"]; const prefixWhere = { OR: fields.map((field) => ({ [field]: { startsWith: q } })) }; const containsWhere = { OR: fields.map((field) => ({ [field]: { contains: q } })) }; const records = q ? await prefixFirstSearch("drugDiseaseKnowledge", prefixWhere, containsWhere, q, fields, 400, ["diseaseIdentity"]) : await terminologySearch("drugDiseaseKnowledge", {}, q, fields, 400, ["diseaseIdentity"]); const unique = records.filter((item, index, list) => list.findIndex((candidate) => (candidate.diseaseIdentity || candidate.normalizedDisease) === (item.diseaseIdentity || item.normalizedDisease)) === index).slice(0, limit); send(res, 200, { items: unique.map((item) => ({ display: item.existingDisease, normalizedName: item.normalizedDisease, code: item.umlsCui ? `UMLS:${item.umlsCui}` : null, diseaseIdentity: item.diseaseIdentity, conceptName: item.conceptName || null, snomedName: item.snomedName || null, source: item.source, datasetVersion: item.datasetVersion })) }, req.requestId); }));
  app.get("/api/v1/terminology/adverse-events", authenticate, (req, res) => send(res, 200, { version: "2026.08", items: ["Nausea", "Rash", "Dizziness", "Headache", "Diarrhea", "Fatigue"] }, req.requestId));

  app.get("/api/v1/patient-intake-drafts/:scope", authenticate, asyncRoute(async (req, res) => { const draft = await prisma.intakeDraft.findUnique({ where: { clinicianId_scope: { clinicianId: req.auth.clinicianId, scope: req.params.scope } } }); if (!draft) throw Object.assign(new Error("Draft not found."), { status: 404, code: "DRAFT_NOT_FOUND" }); send(res, 200, draft, req.requestId); }));
  app.put("/api/v1/patient-intake-drafts/:scope", authenticate, asyncRoute(async (req, res) => { const input = draftSchema.parse(req.body); const existing = await prisma.intakeDraft.findUnique({ where: { clinicianId_scope: { clinicianId: req.auth.clinicianId, scope: req.params.scope } } }); if (input.expectedVersion && existing && input.expectedVersion !== existing.version) throw conflict(); const draft = await prisma.intakeDraft.upsert({ where: { clinicianId_scope: { clinicianId: req.auth.clinicianId, scope: req.params.scope } }, update: { payload: input.payload, version: { increment: 1 } }, create: { clinicianId: req.auth.clinicianId, scope: req.params.scope, payload: input.payload } }); send(res, 200, draft, req.requestId); }));
  app.delete("/api/v1/patient-intake-drafts/:scope", authenticate, asyncRoute(async (req, res) => { await prisma.intakeDraft.deleteMany({ where: { clinicianId: req.auth.clinicianId, scope: req.params.scope } }); res.status(204).end(); }));

  app.use(notFound);
  app.use(errorHandler);
  return app;
};
