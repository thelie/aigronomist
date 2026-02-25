import NextAuth, { type DefaultSession } from "next-auth";
import Credentials from "next-auth/providers/credentials";

declare module "next-auth" {
  interface Session {
    accessToken: string;
    user: {
      role: string;
      orgId: string;
    } & DefaultSession["user"];
  }
}

export const { handlers, auth, signIn, signOut } = NextAuth({
  providers: [
    Credentials({
      credentials: {
        email: { label: "Email", type: "email" },
        password: { label: "Password", type: "password" },
      },
      async authorize(credentials) {
        const res = await fetch(
          `${process.env.NEXT_PUBLIC_API_URL}/auth/login`,
          {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              email: credentials.email,
              password: credentials.password,
            }),
          }
        );

        if (!res.ok) return null;

        const { access_token } = await res.json();

        // Fetch user profile
        const meRes = await fetch(
          `${process.env.NEXT_PUBLIC_API_URL}/auth/me`,
          { headers: { Authorization: `Bearer ${access_token}` } }
        );
        if (!meRes.ok) return null;

        const user = await meRes.json();
        return { ...user, accessToken: access_token };
      },
    }),
  ],
  callbacks: {
    jwt({ token, user }) {
      if (user) {
        token.accessToken = (user as any).accessToken;
        token.role = (user as any).role;
        token.orgId = (user as any).org_id;
      }
      return token;
    },
    session({ session, token }) {
      session.accessToken = token.accessToken as string;
      session.user.role = token.role as string;
      session.user.orgId = token.orgId as string;
      return session;
    },
  },
  pages: {
    signIn: "/login",
  },
});
