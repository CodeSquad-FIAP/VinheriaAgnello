package br.com.fiap.vinheriaagnello.repository;

import br.com.fiap.vinheriaagnello.model.Cliente;
import br.com.fiap.vinheriaagnello.model.Vinho;

import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;

public final class InMemoryDatabase {
	public static final String SESSION_USER_ATTR = "user";

	private static final AtomicLong CLIENTE_SEQ = new AtomicLong(1);
	private static final AtomicLong VINHO_SEQ = new AtomicLong(1);

	private static final CopyOnWriteArrayList<Cliente> CLIENTES = new CopyOnWriteArrayList<>();
	private static final CopyOnWriteArrayList<Vinho> VINHOS = new CopyOnWriteArrayList<>();

	private static final ConcurrentHashMap<String, String> CREDENTIALS = new ConcurrentHashMap<>();

	static {
		seed();
	}

	private InMemoryDatabase() {
	}

	// O seed NÃO foi alterado aqui de propósito: o provisionamento do admin
	// via ADMIN_USER / ADMIN_PASSWORD_HASH é do PR de segurança #4, que
	// passa a semear o admin só com essas variáveis definidas. Esta branch
	// implementa apenas a verificação por hash em authenticate(), compatível
	// com o valor que #4 guarda. Sem #4, o admin demo da main continua
	// funcionando pelo caminho legado (ver authenticate()).
	private static void seed() {
		Cliente admin = createCliente("Admin", "admin@agnello.com");
		CREDENTIALS.put(admin.getEmail(), "admin");

		createVinho("Brunello di Montalcino", "Tinto", "Toscana, IT", new BigDecimal("429.00"));
		createVinho("Chardonnay Reserva", "Branco", "Mendoza, AR", new BigDecimal("145.00"));
		createVinho("Côtes de Provence", "Rosé", "Provence, FR", new BigDecimal("180.00"));
	}

	public static Cliente createCliente(String nome, String email) {
		Cliente c = new Cliente(CLIENTE_SEQ.getAndIncrement(), nome, email);
		CLIENTES.add(c);
		return c;
	}

	public static List<Cliente> listClientes() {
		return Collections.unmodifiableList(new ArrayList<>(CLIENTES));
	}

	public static Optional<Cliente> findClienteByEmail(String email) {
		return CLIENTES.stream().filter(c -> c.getEmail().equalsIgnoreCase(email)).findFirst();
	}

	public static void upsertCredential(String email, String senha) {
		CREDENTIALS.put(email, senha);
	}

	/**
	 * Verifica a senha informada contra a credencial armazenada.
	 *
	 * Formatos aceitos para a credencial armazenada:
	 * <ul>
	 *   <li>SHA-256 em hexadecimal (64 caracteres): é o formato de
	 *   ADMIN_PASSWORD_HASH (ver README). A senha informada passa por
	 *   SHA-256 e a comparação usa MessageDigest.isEqual (tempo constante).
	 *   Gere o hash com ferramenta externa, ex.:
	 *   {@code printf '%s' 'sua-senha-local' | sha256sum}</li>
	 *   <li>Qualquer outro valor: comparação direta (caminho legado). É o
	 *   caso do seed atual da main (senha demo em texto claro) e das senhas
	 *   criadas pela tela de cadastro (upsertCredential), que ainda grava
	 *   texto claro — ver pendências no PR.</li>
	 * </ul>
	 *
	 * Hashes BCrypt ({@code $2a$}/{@code $2b$}...) NÃO são aceitos por esta
	 * implementação: o pom.xml não tem biblioteca BCrypt e nenhuma foi
	 * adicionada aqui. Gere ADMIN_PASSWORD_HASH como SHA-256 hex conforme
	 * o README. Suporte a BCrypt é melhoria futura (exige dependência).
	 * SHA-256 sem salt não é tão resistente quanto BCrypt; é o compromisso
	 * documentado para não introduzir dependência sem verificar o build —
	 * e é estritamente melhor que a comparação em texto claro anterior.
	 */
	public static boolean authenticate(String email, String senha) {
		if (email == null || senha == null) return false;
		String expected = CREDENTIALS.get(email);
		if (expected == null) return false;
		if (isSha256Hex(expected)) {
			return MessageDigest.isEqual(
					sha256Hex(senha).getBytes(StandardCharsets.UTF_8),
					expected.toLowerCase(Locale.ROOT).getBytes(StandardCharsets.UTF_8));
		}
		return expected.equals(senha);
	}

	static boolean isSha256Hex(String value) {
		return value != null && value.matches("[0-9a-fA-F]{64}");
	}

	static String sha256Hex(String senha) {
		try {
			byte[] digest = MessageDigest.getInstance("SHA-256")
					.digest(senha.getBytes(StandardCharsets.UTF_8));
			StringBuilder hex = new StringBuilder(64);
			for (byte b : digest) {
				hex.append(String.format("%02x", b));
			}
			return hex.toString();
		} catch (NoSuchAlgorithmException e) {
			throw new IllegalStateException("SHA-256 indisponível no JDK", e);
		}
	}

	public static Vinho createVinho(String nome, String tipo, String origem, BigDecimal preco) {
		Vinho v = new Vinho(VINHO_SEQ.getAndIncrement(), nome, tipo, origem, preco);
		VINHOS.add(v);
		return v;
	}

	public static List<Vinho> listVinhos() {
		return Collections.unmodifiableList(new ArrayList<>(VINHOS));
	}
}
