package com.cinebook.config;

import com.cinebook.domain.entity.Movie;
import com.cinebook.domain.repository.MovieRepository;
import lombok.extern.slf4j.Slf4j;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Description;

import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;

/**
 * Registers Spring AI function-calling tools available to the Java backend ChatClient.
 */
@Configuration
@Slf4j
public class AiToolConfig {

    public record MovieCatalogSearchRequest(String query) {}

    @Bean("searchCineBookCatalog")
    @Description("Search active movies currently playing in the CineBook catalog by title, genre, language, or description keyword.")
    public Function<MovieCatalogSearchRequest, String> searchCineBookCatalog(MovieRepository movieRepository) {
        return request -> {
            String raw = request != null && request.query() != null ? request.query().trim().toLowerCase() : "";
            log.info("Spring AI tool invoked: searchCineBookCatalog(query='{}')", raw);
            List<Movie> active = movieRepository.findByIsActiveTrueOrderByReleaseDateDesc();
            String[] tokens = raw.split("\\W+");
            List<Movie> matches = active.stream()
                    .filter(m -> {
                        if (raw.isEmpty()) {
                            return true;
                        }
                        String hay = (String.valueOf(m.getTitle()) + " "
                                + String.valueOf(m.getGenre()) + " "
                                + String.valueOf(m.getLanguage()) + " "
                                + String.valueOf(m.getDescription())).toLowerCase();
                        if (hay.contains(raw)) {
                            return true;
                        }
                        for (String tok : tokens) {
                            if (tok.length() > 2 && hay.contains(tok)) {
                                return true;
                            }
                        }
                        return false;
                    })
                    .limit(8)
                    .toList();
            if (matches.isEmpty()) {
                return "No matching movies found in the CineBook catalog for query: " + raw;
            }
            return matches.stream()
                    .map(m -> String.format("Title: %s | Genre: %s | Language: %s | Rating: %s",
                            m.getTitle(), m.getGenre(), m.getLanguage(), m.getRating()))
                    .collect(Collectors.joining("\n"));
        };
    }
}
