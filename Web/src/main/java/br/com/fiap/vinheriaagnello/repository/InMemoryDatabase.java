package br.com.fiap.vinheriaagnello.repository;

import br.com.fiap.vinheriaagnello.model.Cliente;
import br.com.fiap.vinheriaagnello.model.Vinho;
import org.mindrot.jbcrypt.BCrypt;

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

	/** Custo do BCrypt (2^12 rodadas) usado ao gerar hashes novos. */
	private static final int BCRYPT_COST = 12;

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

	// Seed do PR de segurança #4 (fundido aqui): nenhuma credencial fica
	// versionada neste arquivo. O admin só é semeado se as variáveis de
	// ambiente ADMIN_USER e ADMIN_PASSWORD_HASH estiverem definidas; em
	// produção (APP_ENV=prod/production) a falta delas gera erro claro.
	// Sem as variáveis, nenhum admin é semeado — cadastre-se pela tela
	// de cadastro. ADMIN_PASSWORD_HASH aceita hash BCrypt ($2a$,
	// recomendado; $2b$ NÃO é aceito — jbcrypt 0.4 não entende essa revisão) ou SHA-256 em hexadecimal (legado, ver authenticate()).
	private static void seed() {
		String adminUser = System.getenv("ADMIN_USER");
		String adminPasswordHash = System.getenv("ADMIN_PASSWORD_HASH");
		if (adminUser != null && !adminUser.isBlank()
				&& adminPasswordHash != null && !adminPasswordHash.isBlank()) {
			Cliente admin = createCliente("Admin", adminUser);
			CREDENTIALS.put(admin.getEmail(), adminPasswordHash);
		} else if ("prod".equalsIgnoreCase(System.getenv("APP_ENV"))
				|| "production".equalsIgnoreCase(System.getenv("APP_ENV"))) {
			throw new IllegalStateException(
					"ADMIN_USER e ADMIN_PASSWORD_HASH sao obrigatorios em producao e nao foram definidos.");
		}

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

	/**
	 * Grava a credencial já como hash BCrypt (com salt, custo 12): a senha
	 * em texto claro nunca é armazenada. Usado pela tela de cadastro
	 * (ClienteCadastroServlet). Ver {@link #hashPassword(String)}.
	 */
	public static void upsertCredential(String email, String senha) {
		CREDENTIALS.put(email, hashPassword(senha));
	}

	/**
	 * Gera um hash BCrypt da senha informada (salt aleatório, custo 12).
	 * O hash gerado é {@code $2a$} (formato do jbcrypt 0.4) — o único
	 * formato BCrypt aceito pelo login.
	 * Também serve para gerar ADMIN_PASSWORD_HASH fora da aplicação.
	 * Limitação conhecida do BCrypt: senhas com mais de 72 bytes são
	 * truncadas antes do hash.
	 */
	public static String hashPassword(String senha) {
		if (senha == null || senha.isBlank()) {
			throw new IllegalArgumentException("senha não pode ser vazia");
		}
		return BCrypt.hashpw(senha, BCrypt.gensalt(BCRYPT_COST));
	}

	/**
	 * Verifica a senha informada contra a credencial armazenada.
	 *
	 * Formatos aceitos para a credencial armazenada:
	 * <ul>
	 *   <li>BCrypt ({@code $2a$}, 60 caracteres) —
	 *   recomendado. {@code $2b$} NÃO é aceito (jbcrypt 0.4 não
	 *   entende essa revisão; um hash $2b$ é recusado, sem HTTP 500). É o formato que {@link #upsertCredential(String, String)}
	 *   grava para o cadastro e o formato recomendado para
	 *   ADMIN_PASSWORD_HASH (ver README). Verificação com
	 *   {@code BCrypt.checkpw} (tempo constante).</li>
	 *   <li>SHA-256 em hexadecimal (64 caracteres) — legado, mantido para
	 *   compatibilidade de migração: quem já gerou ADMIN_PASSWORD_HASH
	 *   como SHA-256 continua logando sem trocar nada. A senha informada
	 *   passa por SHA-256 e a comparação usa MessageDigest.isEqual
	 *   (tempo constante). Para migrar, gere um hash BCrypt e troque a
	 *   variável de ambiente. Gere o SHA-256 com ferramenta externa, ex.:
	 *   {@code printf '%s' 'sua-senha-local' | sha256sum}</li>
	 *   <li>Qualquer outro valor: comparação direta (caminho legado).
	 *   Nenhuma credencial nova é gravada assim — só existe para
	 *   credenciais semeadas antes desta mudança.</li>
	 * </ul>
	 */
	public static boolean authenticate(String email, String senha) {
		if (email == null || senha == null) return false;
		String expected = CREDENTIALS.get(email);
		if (expected == null) return false;
		if (isBcryptHash(expected)) {
			return BCrypt.checkpw(senha, expected);
		}
		if (isSha256Hex(expected)) {
			return MessageDigest.isEqual(
					sha256Hex(senha).getBytes(StandardCharsets.UTF_8),
					expected.toLowerCase(Locale.ROOT).getBytes(StandardCharsets.UTF_8));
		}
		return expected.equals(senha);
	}

	// Só $2a$ é aceito: o jbcrypt 0.4 não entende $2b$ (Invalid salt
	// revision) e BCrypt.checkpw() lançaria HTTP 500 no login. Um hash
	// $2b$ não casa aqui (nem como SHA-256) e cai na comparação direta,
	// que é recusada — sem exceção.
	static boolean isBcryptHash(String value) {
		return value != null && value.matches("\\$2a\\$\\d{2}\\$[./A-Za-z0-9]{53}");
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
