import { existsSync } from "node:fs";
import { resolve } from "node:path";
import argon2 from "argon2";
import { config as loadEnv } from "dotenv";
import { PrismaClient } from "@prisma/client";

for (const candidate of [
  resolve(process.cwd(), ".env"),
  resolve(process.cwd(), "../../.env"),
]) {
  if (existsSync(candidate)) {
    loadEnv({ path: candidate, quiet: true });
    break;
  }
}

const prisma = new PrismaClient();

const username = process.env.SEED_ADMIN_USERNAME?.trim();
const password = process.env.SEED_ADMIN_PASSWORD;

if (!username || !password || password.length < 12 || password === "Oct0puspass") {
  throw new Error("Set SEED_ADMIN_USERNAME and a unique SEED_ADMIN_PASSWORD of at least 12 characters before seeding.");
}

try {
  const existing = await prisma.user.findUnique({
    where: { usernameNormalized: username.toLowerCase() },
  });

  if (!existing) {
    await prisma.user.create({
      data: {
        username,
        usernameNormalized: username.toLowerCase(),
        passwordHash: await argon2.hash(password, { type: argon2.argon2id }),
        role: "ADMIN",
        accessTier: "FULL_DEMO",
        expiresAt: null,
        mustChangePassword: true,
      },
    });
    console.log(`Seeded administrator: ${username}`);
  } else {
    if (existing.role !== "ADMIN") {
      throw new Error("The selected username already belongs to a non-administrator; no changes were made.");
    }
    console.log(`Administrator already exists; no changes made: ${username}`);
  }
} finally {
  await prisma.$disconnect();
}
